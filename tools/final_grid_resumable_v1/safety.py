"""Existing host controls and persistent absolute deadlines for every session."""
from datetime import datetime, timezone, timedelta
from pathlib import Path
from tools.final_grid_v2.common import SafetyError, read, require, identity
from tools.final_grid_resourcewait_v1.domain import disposable

def boot(c):
    if disposable(c) and c.get('fixture_boot_file'):
        return Path(c['fixture_boot_file']).read_text().strip()
    return identity()['boot_id']

def static(c):
    from tools.final_grid_resourcewait_v1.domain import inherited_static
    inherited_static(c)

def prior_sessions(c):
    """A prohibited terminal is a durable latch, not cleared by restarting."""
    for path in sorted(Path(c['session_root']).glob('*/TERMINAL.json')):
        record=read(path)
        require(record.get('resume_allowed') is True, 'Prior prohibited session stop: '+str(path))
    for path in Path(c['session_root']).glob('*/ERROR.json'):
        terminal=path.parent/'TERMINAL.json'
        require(terminal.exists() and read(terminal).get('resume_allowed') is True,'Unresolved error receipt from prior session: '+str(path))
    from .ledger import replay
    for event in replay(c['ledger_root'])['events']:
        if event['kind']=='SESSION_TERMINAL':
            require(event['evidence'].get('resume_allowed') is True,'Prior prohibited ledger terminal stop')
    # An unfinished session is recoverable only after process absence has been
    # established under the shared study lock by the controller.

def idle(c, study=None):
    import os
    for path in Path(c['session_root']).glob('*/SESSION.json'):
        owner=read(path)['controller']
        if owner['pid']==os.getpid():continue
        try:
            current=identity(owner['pid'])
            state=Path('/proc',str(owner['pid']),'stat').read_text().rsplit(')',1)[1].split()[0]
            require(current!=owner or state=='Z','Another session controller is still active')
        except (FileNotFoundError,ProcessLookupError):pass
    if disposable(c):
        require(not Path(c['fixture_root'],'ACTIVE_PROCESS').exists(), 'Fixture process still active')
        return
    from tools.final_grid_resourcewait_v1.route_check import host_idle
    host_idle()
    for path in Path('/proc').iterdir():
        if not path.name.isdigit() or int(path.name)==os.getpid():continue
        try:
            if path.stat().st_uid!=os.getuid():continue
            argv=(path/'cmdline').read_bytes().split(b'\0')
            require(not any(x in argv for x in (b'tools.final_grid_resumable_v1.worker_guard',b'tools.final_grid_resumable_v1.verification')),'Existing resumable worker/auditor remains active')
        except (FileNotFoundError,ProcessLookupError):pass
    if study is not None:
        from tools.final_grid_v2.resources import counters
        for child in study.root.iterdir():
            if child.is_dir() and child.name!='controller':
                require(counters(child/'cgroup.events')['populated']==0,'Active process tree at idle boundary')

def reserve(c, seconds=0, stage=None):
    """Wall deadlines continue across reboot, wait, recovery, and verification."""
    controls=read(c['execution_controls']);lineage=read(c['deadline_lineage'])
    ends=[lineage.get('campaign_end_utc')]
    if stage is not None:
        key=str(stage)
        end=lineage.get('stage_end_utc',{}).get(key)
        if end is None:
            from .ledger import replay
            starts=[e for e in replay(c['ledger_root'])['events'] if e['kind']=='STAGE_START' and e['evidence']['stage']==stage]
            if starts:end=(datetime.fromisoformat(starts[0]['utc'])+timedelta(seconds=controls['stage_seconds'])).isoformat()
        ends.append(end)
    now=datetime.now(timezone.utc)
    for end in ends:
        if end and (datetime.fromisoformat(end)-now).total_seconds()<=seconds:
            raise SafetyError('Inherited absolute campaign/stage deadline reserve exhausted')

def live(c, initial=False):
    static(c)
    from tools.final_grid_resourcewait_v1.transport import snapshot
    from tools.final_grid_v2.resources import check_health
    check_health(snapshot(c),read(c['execution_controls']),initial=initial)
    reserve(c)
