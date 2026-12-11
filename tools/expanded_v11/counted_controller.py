"""Separately fingerprinted exact-document-count engineering control."""
from .common import *


def perform(settings,*,timeout,resume=False,fixture=False):
    from tools.expanded_v9 import common
    from .controller import perform as previous
    old=common.run
    from .supervision import run as supervised
    binding={str(Path(__file__).with_name(name)):sha(Path(__file__).with_name(name))
             for name in ['count_cache.py','worker_counted.py','fit_metadata.py','memory.py',
                          'worker.py','supervision.py','controller.py','counted_controller.py']}
    def execute(command,log,seconds):
        if not fixture:
            command=list(command)
            assert command[1:3]==['-m','tools.expanded_v11.worker']
            command[2]='tools.expanded_v11.worker_counted'
        result=supervised(command,log,seconds);result['v11_count_replay_implementation']=binding
        if any(sha(p)!=h for p,h in binding.items()):result['status']='PROCESS_FAILED'
        return result
    common.run=execute
    try:return previous(settings,timeout=timeout,resume=resume,fixture=fixture)
    finally:common.run=old
