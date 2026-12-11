"""Create-only disposable V11 adapter around the verified V10 controller.

No APPROVED_FINAL path is exposed. Production activation requires a separately
approved implementation binding and a corresponding final-worker authorization.
"""
from .common import *


def perform(settings, *, timeout, resume=False, fixture=False, managed=True):
    if settings.get('scope') != 'DISPOSABLE_NONFINAL_SMOKE':
        raise ValueError('Only disposable V11 engineering checks are permitted')
    from tools.expanded_v10 import controller as previous
    from tools.expanded_v9 import common
    old_out, old_run = previous.OUT, common.run
    worker_hash = sha(Path(__file__).with_name('worker.py'))
    memory_hash = sha(Path(__file__).with_name('memory.py'))
    def execute(command, log, seconds):
        if managed and not fixture:
            command = list(command)
            assert command[1:3] == ['-m', 'tools.expanded_v10.worker']
            command[2] = 'tools.expanded_v11.worker'
        result = old_run(command, log, seconds)
        result['v11_worker_sha256'] = worker_hash
        result['v11_memory_sha256'] = memory_hash
        if sha(Path(__file__).with_name('worker.py')) != worker_hash or sha(Path(__file__).with_name('memory.py')) != memory_hash:
            result['status'] = 'PROCESS_FAILED'
            result['implementation_changed_during_execution'] = True
        return result
    previous.OUT, common.run = OUT, execute
    try:
        return previous.perform(settings, timeout=timeout, resume=resume, fixture=fixture)
    finally:
        previous.OUT, common.run = old_out, old_run

