"""Prospective Linux lifecycle/health gates; never imports scientific implementations."""
import ctypes,json,os,time
from pathlib import Path

def enable_subreaper():
    libc=ctypes.CDLL(None,use_errno=True)
    if libc.prctl(36,1,0,0,0)!=0:raise OSError(ctypes.get_errno(),'PR_SET_CHILD_SUBREAPER failed')

def cleanup_barrier(seconds):
    end=time.monotonic()+seconds;reaped=[]
    while True:
        while True:
            try:pid,status=os.waitpid(-1,os.WNOHANG)
            except ChildProcessError:pid=0
            if not pid:break
            reaped.append({'pid':pid,'wait_status':status})
        children=Path('/proc/self/task/'+str(os.getpid())+'/children').read_text().split()
        if not children or time.monotonic()>=end:break
        time.sleep(.02)
    return {'clear':not children,'remaining_child_pids':[int(p) for p in children],'reaped':reaped}

def health(limits,baseline=None):
    mem={k:int(v.strip().split()[0])*1024 for k,v in (x.split(':',1) for x in Path('/proc/meminfo').read_text().splitlines()) if k in {'MemAvailable','SwapFree','SwapTotal'}}
    oom=int(next(x.split()[1] for x in Path('/proc/vmstat').read_text().splitlines() if x.startswith('oom_kill ')))
    full=next(x for x in Path('/proc/pressure/memory').read_text().splitlines() if x.startswith('full '));psi=float(dict(x.split('=') for x in full.split()[1:])['avg10'])
    reasons=[]
    if mem['MemAvailable']<limits['min_mem_available_bytes']:reasons.append('LOW_AVAILABLE_MEMORY')
    if mem['SwapTotal'] and mem['SwapFree']<limits['min_swap_free_bytes_when_swap_enabled']:reasons.append('LOW_FREE_SWAP')
    if psi>limits['max_memory_psi_full_avg10_percent']:reasons.append('HIGH_MEMORY_PRESSURE')
    if baseline is not None and oom!=baseline:reasons.append('GLOBAL_OOM_COUNTER_CHANGED')
    return {'safe':not reasons,'reasons':reasons,'memory':mem,'psi_full_avg10_percent':psi,'oom_kill_counter':oom}
