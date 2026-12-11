"""One host-side process snapshot. No signals, polling, subjects or controller imports."""
import datetime,json,os,sys
from pathlib import Path

def snapshot():
    host=Path('/proc/1/comm').read_text().strip()=='systemd'
    found=[]; errors=[]
    for p in Path('/proc').iterdir():
        if not p.name.isdigit():continue
        try:
            if p.stat().st_uid!=os.getuid():continue
            argv=[s.decode(errors='replace') for s in (p/'cmdline').read_bytes().split(b'\0') if s]
            modules={'tools.final_95.worker','tools.final_95.controller','tools.expanded_v11.worker','tools.expanded_v11.execution_controller','tools.expanded_v9.controller','tools.expanded_v10.controller'}
            matched=any(Path(s).name in {'continuation_controller.py','remaining_controller.py','full_grid_controller.py'} or s in modules or ('/tools/' in s and Path(s).name in {'worker.py','controller.py','execution_controller.py'}) for s in argv)
            if matched:found.append({'pid':int(p.name),'argv':argv,'stat':(p/'stat').read_text()})
        except (FileNotFoundError,ProcessLookupError):pass
        except PermissionError as exc:errors.append(str(exc))
    return {'captured_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'boot_id':Path('/proc/sys/kernel/random/boot_id').read_text().strip(),'host_pid_namespace_confirmed':host,'matching_processes':found,'errors':errors,'clear_to_prepare_new_claim':host and not found and not errors}
if __name__=='__main__':
    r=snapshot(); print(json.dumps(r,indent=2))
    raise SystemExit(0 if r['clear_to_prepare_new_claim'] else 2)
