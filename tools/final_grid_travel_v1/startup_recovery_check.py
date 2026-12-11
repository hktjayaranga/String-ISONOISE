"""Independent read-only startup proof. Does not import the recovery adjudicator.

Consumes original chains, files, kernel observations and inherited qualification;
never synthesizes ACTOR_END, scientific dispositions, or learner outputs.
"""
import json,os
from pathlib import Path
from tools.final_grid_v2.common import read,sha,require,identity,utc
from tools.final_grid_resumable_v1.ledger import replay
from tools.final_grid_resourcewait_v1.domain import disposable

PROFILE='GLOBAL_OOM_DURING_IDLE_STARTUP_BIND'

def classify(rows,failures,actors,plan,s):
    begins={r['evidence']['actor_id']:r for r in rows if r['kind']=='ACTOR_BEGIN'}
    accepted={r['evidence']['actor_id']:r for r in rows if r['kind']=='LAUNCH_ACCEPTED'}
    historical={r['actor_id']:r for r in plan['historical_startups']}
    eligible=set();failure_hashes=[];baseline_sequences=[]
    targets={r['evidence']['actor_id'] for r in failures+actors}
    for aid in targets:
        require(aid in begins and begins[aid]['evidence']['role'] in {'launch','bind'},'Unclassified administrative actor')
        launch_id=aid
        if begins[aid]['evidence']['role']=='bind':
            candidates=[r for r in accepted.values() if r['sequence']<begins[aid]['sequence']]
            require(candidates,'Unbound startup binder');launch_id=max(candidates,key=lambda r:r['sequence'])['evidence']['actor_id']
        require(launch_id in accepted,'Startup was not accepted')
        start=accepted[launch_id];begin=begins[launch_id]
        require(begin['evidence']['role']=='launch','Startup acceptance is not owned by a launcher')
        terminals=[r for r in failures if r['evidence']['actor_id']==launch_id]
        end_sequence=terminals[-1]['sequence'] if terminals else len(rows)+1
        later=[r['sequence'] for r in rows if r['sequence']>start['sequence'] and r['kind']=='ACTOR_BEGIN' and r['evidence']['role']=='launch']
        if later:end_sequence=min(end_sequence,min(later))
        segment=[r for r in rows if start['sequence']<r['sequence']<end_sequence]
        require(not any(r['kind']=='CLAIM_ADMITTED' or r['kind']=='SERVICE' and r['evidence']['role']=='controller' or r['kind']=='ACTOR_BEGIN' and r['evidence']['role'] in {'worker','verify','cli'} for r in segment),'Startup reached scientific execution or controller submission')
        if launch_id in historical:
            h=historical[launch_id]
            require(begin['sha256']==h['begin_sha256'] and start['sha256']==h['accepted_sha256'],'Investigated historical startup changed')
            require([r['sha256'] for r in terminals]==h['failure_sha256s'],'Historical failure differs')
            require(sha(h['log_path'])==h['log_sha256'],'Investigated startup log changed')
            if h['failure_sha256s']:
                require(Path(h['log_path']).read_text().rstrip().endswith('tools.final_grid_v2.common.SafetyError: Global/unattributed OOM activity'),'Historical failure diagnosis differs')
            n=h['ledger_sequence'];head=h['ledger_head']
        else:
            require('ledger_sequence' in start['evidence'],'Future startup lacks a claim boundary')
            markers=[r for r in segment if r['kind']=='STARTUP_RESOURCE_FAILURE']
            require(len(markers)==1,'Unknown startup failure; independent investigation required')
            m=markers[0]['evidence'];b=begins.get(m['actor_id'])
            require(b and b['evidence']['role']=='bind' and b['evidence']['owner']==m['owner'] and start['sequence']<b['sequence']<markers[0]['sequence'],'Failure marker is not an owned startup binder')
            require(m['profile']==PROFILE and m['error_type']=='SafetyError' and m['error']=='Global/unattributed OOM activity','Ineligible startup failure type')
            before=m['reference'];after=m['observed']
            require(before['boot_id']==after['boot_id']==m['owner']['boot_id'] and after['global_oom_kill']>before['global_oom_kill'],'No positive startup OOM evidence')
            n=start['evidence']['ledger_sequence'];head=start['evidence']['ledger_head']
            require(m['ledger_sequence']>=n and s['events'][m['ledger_sequence']-1]['event_sha256']==m['ledger_head'],'Failure marker ledger changed')
        require(0<n<=s['sequence'] and s['events'][n-1]['event_sha256']==head,'Startup baseline ledger changed')
        # The current recovery boundary is stronger than simply comparing counts:
        # no identity transition, stage start or scientific terminal is allowed.
        require(all(e.get('unit_id') is None and e['kind'] in {'BOUNDARY_RESOURCES','RESOURCE_WAIT','RESOURCE_WAIT_ELAPSED_ADJUSTMENT','RESOURCE_RECOVERED','RESOURCE_WAIT_EXPIRED'} and e['evidence'].get('startup_gate') is True for e in s['events'][n:]),'Scientific or unexplained ledger activity after failed startup')
        eligible.add(launch_id)
        eligible.update(r['evidence']['actor_id'] for r in segment if r['kind']=='ACTOR_BEGIN' and r['evidence']['role']=='bind')
        baseline_sequences.append(n)
        failure_hashes.extend(r['sha256'] for r in terminals)
    require(all(r['evidence']['actor_id'] in eligible for r in actors),'Unreconciled actor outside evidenced startup')
    return sorted(set(failure_hashes)),sorted(r['evidence']['actor_id'] for r in actors)

def prior_stops(c,s):
    # Invoke the independently approved specific sampler exception only. No
    # startup recovery logic may classify or clear a scientific STOP.
    from . import policy
    from tools.final_grid_samplerfix_v1 import policy as sampler
    original=read(read(policy.base(c)[policy.KEY])['parent_campaign'])
    p,_=sampler.authority(original)
    for path in Path(c['session_root']).glob('*/TERMINAL.json'):
        r=read(path)
        if r.get('resume_allowed') is not True:
            require(str(path.resolve())==str(Path(p['terminal_path']).resolve()) and sha(path)==p['bindings']['terminal']['sha256'],'Prohibited scientific session STOP')
    for path in Path(c['session_root']).glob('*/ERROR.json'):
        t=path.parent/'TERMINAL.json';require(t.exists(),'Unresolved scientific error')
        if read(t).get('resume_allowed') is not True:require(str(path.resolve())==p['error_path'] and sha(path)==p['bindings']['error']['sha256'],'Prohibited scientific error')
    for e in s['events']:
        if e['kind']=='SESSION_TERMINAL' and e['evidence'].get('resume_allowed') is not True:
            require(e['sequence']==p['stop_sequence'] and e['event_sha256']==p['stop_event_sha256'],'Prohibited scientific ledger STOP')
    for folder in Path(c['session_root']).iterdir():
        if not folder.is_dir() or not (folder/'SESSION.json').exists():continue
        t=folder/'TERMINAL.json';r=folder/'FINAL_RECONCILIATION.json'
        if not t.exists() and not r.exists():
            # Existing resumable reconciliation can close a crashed old session
            # in the ledger without fabricating sidecar files in its directory.
            closed=[e for e in s['events'] if e['session_id']==folder.name and e['kind']=='SESSION_TERMINAL']
            require(closed and closed[-1]['evidence'].get('resume_allowed') is True,'Unclosed scientific session')
            continue
        require(t.exists() and r.exists() and read(r)==read(t)['ledger'],'Unclosed scientific session')

def history(c,plan,s):
    files=0;units=0;refs={}
    path=plan['bindings']['preservation']['path']
    require(sha(path)==plan['bindings']['preservation']['sha256'],'Preservation inventory changed')
    with open(path) as stream:
        for line in stream:
            row=json.loads(line);require(sha(row['path'])==row['sha256'],'Historical file changed: '+row['path']);files+=1
    for e in s['events']:
        if e.get('unit_id') and e['evidence'].get('completion_sha256'):refs[e['unit_id']]=e['evidence']['completion_sha256']
    for u in s['bootstrap']['units']:
        uid=u['unit_id'];status=s['statuses'][uid];folder=Path(c['output'])/uid
        if status=='UNATTEMPTED':
            require(not folder.exists() and not (Path(c['consumed_root'])/(uid+'.json')).exists(),'Unattempted identity has consumed artifacts')
        if status not in {'VERIFIED','FAILED'}:continue
        p=folder/'completion.json';d=read(p)
        if uid in refs:require(sha(p)==refs[uid],'Completion differs from scientific ledger')
        require(d.get('artifacts'),'Missing outcome artifacts')
        for a in d['artifacts']:
            require(Path(a['path']).resolve().is_relative_to(folder.resolve()) and sha(a['path'])==a['sha256'],'Scientific artifact changed: '+a['path']);files+=1
        units+=1
    return dict(files=files,completed_outcomes=units)

def processes(c,rows,ignore_actor):
    from . import control
    from .clearance import service
    if not disposable(c):
        require(Path('/proc/1/comm').read_text().strip() in {'systemd','init'},'Recovery proof must run in the ordinary host PID namespace')
    for r in rows:
        if r['kind']=='ACTOR_BEGIN' and r['evidence']['actor_id']!=ignore_actor:
            require(not control.alive(r['evidence']['owner']),'Relevant process is still alive')
    for proc in Path('/proc').iterdir():
        if not proc.name.isdigit() or int(proc.name)==os.getpid():continue
        try:
            if proc.stat().st_uid!=os.getuid():continue
            args=(proc/'cmdline').read_bytes().split(b'\0')
            if b'tools.final_grid_travel_v1.entry' in args:
                index=args.index(b'tools.final_grid_travel_v1.entry');role=args[index+1:index+2]
                require(role not in ([b'launch'],[b'bind'],[b'qualify'],[b'qualify-fixture'],[b'recovery-qualify'],[b'cli'],[b'worker'],[b'verify']),'Live execution entry remains')
        except (FileNotFoundError,ProcessLookupError):pass
    from tools.final_grid_resumable_v1 import safety
    safety.idle(c)
    services=[service(c,r['evidence']['name']) for r in rows if r['kind']=='SERVICE']
    for p in Path(c['session_root']).glob('*/startup_resources.json'):
        cg=read(p).get('root')
        if cg and not disposable(c):
            path=Path(cg);require(path.resolve().is_relative_to(Path('/sys/fs/cgroup')),'Invalid scientific cgroup')
            if path.exists():require('populated 0' in (path/'cgroup.events').read_text(),'Scientific cgroup populated')
    return services

def prove(c,plan,rows,failures,actors,ignore_actor,qualification=None,history=True):
    from . import control
    # Re-read both chains independently of the caller's candidate classification.
    require(control.journal(c)==rows,'Control evidence changed during proof')
    s=replay(c['ledger_root'])
    require(not any(v in {'CLAIMED','ACTIVE','COMPLETED_UNVERIFIED'} for v in s['statuses'].values()),'Scientific identity remains unresolved')
    f,a=classify(rows,failures,actors,plan,s)
    prior_stops(c,s);services=processes(c,rows,ignore_actor)
    from tools.final_grid_resumable_v1 import safety,controller
    next_uid=next((u['unit_id'] for u in s['bootstrap']['units'] if s['statuses'][u['unit_id']]=='UNATTEMPTED'),None)
    safety.reserve(c,4700,controller.stage_of(c,next_uid) if next_uid else None)
    checked=globals()['history'](c,plan,s) if history else None
    if qualification:
        from tools.final_grid_resourcewait_v1.qualification import validate
        validate(dict(c,host_qualification=str(qualification)))
        q=read(qualification)
        fallback=0 if disposable(c) else None
        require(q.get('learner_fits',fallback)==0 and q.get('final_units_executed',fallback)==0,'Qualification executed science')
    return dict(status='PASS',utc=utc(),failure_sha256s=f,actor_ids=a,ledger_sequence=s['sequence'],ledger_head=s['chain_sha256'],no_scientific_claim=True,no_live_processes=True,history_intact=bool(checked),history_check=checked,services=services,fresh_qualification=bool(qualification),qualification_path=str(qualification) if qualification else None,qualification_sha256=sha(qualification) if qualification else None)
