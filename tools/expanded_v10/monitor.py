"""External sampled CPU/RSS records; never changes or appends unit artifacts."""
import os
from pathlib import Path
import time
from .common import *


def sample():
    processes={};roots=[]
    for path in Path('/proc').iterdir():
        if not path.name.isdigit():continue
        try:
            raw=(path/'stat').read_text();parts=raw[raw.rfind(')')+2:].split()
            pid=int(path.name)
            processes[pid]=dict(ppid=int(parts[1]),cpu_ticks=int(parts[11])+int(parts[12]),rss_bytes=int(parts[21])*os.sysconf('SC_PAGE_SIZE'))
            args=(path/'cmdline').read_bytes().split(b'\0')
            if b'tools.expanded_v10.worker' in args:
                request=Path(args[-2].decode())
                if request.is_relative_to(OUT):roots.append((pid,request))
        except (FileNotFoundError,PermissionError,IndexError,ValueError,ProcessLookupError):continue
    observations=[]
    for root,request in roots:
        owned={root}
        while True:
            found={pid for pid,p in processes.items() if p['ppid'] in owned}
            if found<=owned:break
            owned|=found
        directory=read(request)['output'];name=Path(directory).name
        row=dict(monotonic=time.monotonic(),worker_pid=root,pids=sorted(owned),
            cpu_seconds=sum(processes[p]['cpu_ticks'] for p in owned if p in processes)/os.sysconf('SC_CLK_TCK'),
            sampled_tree_rss_bytes=sum(processes[p]['rss_bytes'] for p in owned if p in processes))
        append(OUT/'resource_monitor'/(name+'.jsonl'),row);observations.append(row)
    return observations


def main():
    start=time.monotonic()
    while not (OUT/'seven_deadline_execution_report.json').exists() and time.monotonic()-start<6600:
        sample();time.sleep(1)
    create(OUT/'resource_monitor_receipt.json',dict(status='COMPLETED',scope='EXTERNAL_SAMPLED_PROCESS_TREE',
        sample_interval_seconds=1,elapsed_seconds=time.monotonic()-start,
        limitation='Already exited early cases use their worker getrusage profile; sampled live child CPU may fall as children exit'))


if __name__=='__main__':main()
