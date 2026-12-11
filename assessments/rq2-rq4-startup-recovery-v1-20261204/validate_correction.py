"""Focused disposable acceptance. Only inert routing fixtures; never production fits."""
import os,sys,json,tempfile,time,unittest,subprocess
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from tools.final_grid_v2.common import ROOT,read,sha,digest,require,identity,utc,IntegrityError,SafetyError
from tools.final_grid_v2.evidence_store import create
from tools.final_grid_resumable_v1.acceptance import build,wait_for,runtime,done
from tools.final_grid_resumable_v1.ledger import replay,locked,transition,summary
from tools.final_grid_samplerfix_v1.acceptance import alter_synthetic_parent,launch as old_launch,attest as sampler_attest
from tools.final_grid_samplerfix_v1.prepare import prepare as sampler_prepare
from tools.final_grid_samplerfix_v1 import policy as sampler_policy
from tools.final_grid_travel_v1 import policy,control,startup_recovery as recovery
from tools.final_grid_travel_v1.startup_recovery_check import classify,prove,history,prior_stops,processes
from tools.final_grid_travel_v1.prepare import prepare
from tools.final_grid_travel_v1.acceptance import launch,command,custom_runner,pause,await_pause

ASSESSMENT=Path(__file__).resolve().parent
TESTROOT=Path(tempfile.mkdtemp(prefix='isonoise-startup-recovery-'))
old=[dict(path=r['path'],sha256=r['sha256']) for r in read(ASSESSMENT/'ORIGINAL_SOURCE.json')]
implementation=policy.source_inventory()

def setup_fixture():
    root=TESTROOT/'integration';parent=build(root)
    c=alter_synthetic_parent(parent,fixture_crash_unit='routing-fixture-0')
    r=old_launch(parent);require(r['returncode']==0,str(r));wait_for(lambda:done(c));previous=read(runtime(c))
    a=root/'sampler-acceptance.json';create(a,dict(status='PASS',implementation=sampler_policy.source_inventory(),disposable_only=True,production_identities_consumed=0))
    diagnosis=root/'diagnosis.txt';diagnosis.write_text('SYNTHETIC ONLY historical failed native fixture')
    path=sampler_prepare(parent,root/'sampler',a,diagnosis,previous['session_id'],'routing-fixture-0');sampler_attest(path)
    a2=root/'old-travel-acceptance.json';create(a2,dict(status='PASS',implementation=old,production_learner_fits=0,production_identities_consumed=0,disposable_only=True))
    with patch.object(policy,'source_inventory',lambda:old):path=prepare(path,root/'travel',a2,diagnosis)
    c=read(path);out=root/'startup-recovery';out.mkdir()
    a3=out/'synthetic-acceptance.json';create(a3,dict(status='PASS',implementation=implementation,production_learner_fits=0,production_identities_consumed=0,disposable_only=True))
    preserved=out/'preserved.jsonl'
    paths=[p for key in ('ledger_root','session_root','output','consumed_root') for p in Path(c[key]).rglob('*') if p.is_file() and not p.name.endswith('.lock')]
    preserved.write_text(''.join(json.dumps(dict(path=str(p),sha256=sha(p)))+'\n' for p in paths))
    s=replay(c['ledger_root'])
    create(out/'RECOVERY_AMENDMENT.json',dict(model=recovery.MODEL,campaign_path=str(path),campaign_sha256=digest(c),parent_amendment_sha256=sha(c[policy.KEY]),original_implementation=old,implementation=implementation,ledger_sequence=s['sequence'],ledger_head=s['chain_sha256'],snapshot_statuses=s['statuses'],remaining_ids=[u['unit_id'] for u in s['bootstrap']['units'] if s['statuses'][u['unit_id']]=='UNATTEMPTED'],historical_startups=[],bindings=dict(acceptance=dict(path=str(a3),sha256=sha(a3)),preservation=dict(path=str(preserved),sha256=sha(preserved)))))
    e=root/'synthetic-travel-attestation.txt';e.write_text(policy.wording(c,'Synthetic Fixture Researcher'))
    r=command('record','--campaign',path,'--researcher','Synthetic Fixture Researcher','--evidence',e);require(r['returncode']==0,str(r))
    e2=root/'synthetic-recovery-attestation.txt';e2.write_text(recovery.wording(c,'Synthetic Fixture Researcher'))
    denied=command('cli','inspect',path,'--disposable');require(denied['returncode']!=0,'Missing correction decision accepted')
    r=command('recovery-record','--campaign',path,'--researcher','Synthetic Fixture Researcher','--evidence',e2);require(r['returncode']==0,str(r))
    return path,c

class ClassifierTests(unittest.TestCase):
    def setup(self):
        owner=dict(pid=111,start_ticks='222',boot_id='boot')
        def row(n,kind,e,hash):return dict(sequence=n,kind=kind,evidence=e,sha256=hash)
        self.rows=[row(1,'ACTOR_BEGIN',dict(actor_id='launch',role='launch',owner=owner),'begin'),row(2,'LAUNCH_ACCEPTED',dict(actor_id='launch',ledger_sequence=1,ledger_head='h'),'accept'),row(3,'ACTOR_BEGIN',dict(actor_id='bind',role='bind',owner=owner),'binder'),row(4,'STARTUP_RESOURCE_FAILURE',dict(actor_id='bind',owner=owner,profile='GLOBAL_OOM_DURING_IDLE_STARTUP_BIND',reference=dict(boot_id='boot',global_oom_kill=2),observed=dict(boot_id='boot',global_oom_kill=3),ledger_sequence=1,ledger_head='h',error_type='SafetyError',error='Global/unattributed OOM activity'),'marker'),row(5,'ACTOR_END',dict(actor_id='bind',outcome='FAILED'),'ended'),row(6,'LAUNCH_TERMINAL',dict(actor_id='launch',outcome='FAILED'),'failed')]
        self.s=dict(sequence=1,events=[dict(event_sha256='h')]);self.p=dict(historical_startups=[])
    def call(self):return classify(self.rows,[self.rows[-1]],[self.rows[0]],self.p,self.s)
    def test_evidenced_oom_and_orphan_accepted(self):self.setup();self.assertEqual(self.call(),(['failed'],['launch']))
    def test_unknown_failure_denied(self):
        self.setup();self.rows[3]['kind']='UNKNOWN';self.assertRaises(IntegrityError,self.call)
    def test_no_positive_oom_denied(self):
        self.setup();self.rows[3]['evidence']['observed']['global_oom_kill']=2;self.assertRaises(IntegrityError,self.call)
    def test_boot_change_denied(self):
        self.setup();self.rows[3]['evidence']['observed']['boot_id']='other';self.assertRaises(IntegrityError,self.call)
    def test_scientific_claim_denied(self):
        self.setup();self.s['sequence']=2;self.s['events'].append(dict(unit_id='u',kind='UNIT_INTENT'));self.assertRaises(IntegrityError,self.call)
    def test_submission_denied(self):
        self.setup();self.rows.insert(4,dict(sequence=4,kind='SERVICE',evidence=dict(role='controller'),sha256='service'));self.assertRaises(IntegrityError,self.call)
    def test_wrong_actor_denied(self):
        self.setup();self.rows[3]['evidence']['owner']=dict(pid=112,start_ticks='222',boot_id='boot');self.assertRaises(IntegrityError,self.call)
    def test_integrity_error_denied(self):
        self.setup();self.rows[3]['evidence']['error_type']='IntegrityError';self.assertRaises(IntegrityError,self.call)
    def test_bad_prefix_denied(self):
        self.setup();self.rows[1]['evidence']['ledger_head']='changed';self.assertRaises(IntegrityError,self.call)
    def test_multiple_markers_denied(self):
        self.setup();self.rows.insert(4,self.rows[3]);self.assertRaises(IntegrityError,self.call)
    def test_scientific_worker_denied(self):
        self.setup();self.rows[2]['evidence']['role']='worker';self.assertRaises(IntegrityError,self.call)
    def test_deadline_activity_denied(self):
        self.setup();self.s['sequence']=2;self.s['events'].append(dict(unit_id=None,kind='STAGE_START',evidence={}));self.assertRaises(IntegrityError,self.call)
    def test_wait_without_startup_flag_denied(self):
        self.setup();self.s['sequence']=2;self.s['events'].append(dict(unit_id=None,kind='RESOURCE_WAIT',evidence={}));self.assertRaises(IntegrityError,self.call)

def integration():
    path,c=setup_fixture();baseline=summary(c['ledger_root']);root=Path(c['fixture_root'])
    (root/'mode').write_text('before');custom_runner(c)
    # Generate positive failure evidence through the production recording hook,
    # using synthetic host observations and create-only original control events.
    aid='synthetic-failed-startup';dead=dict(pid=99999999,start_ticks='0',boot_id=identity()['boot_id'])
    control.append(c,'ACTOR_BEGIN',actor_id=aid,role='launch',owner=dead)
    s=replay(c['ledger_root']);control.append(c,'LAUNCH_ACCEPTED',actor_id=aid,owner=dead,ledger_sequence=s['sequence'],ledger_head=s['chain_sha256'])
    code="""import sys
from tools.final_grid_v2.common import read,identity,SafetyError
from tools.final_grid_travel_v1 import control,startup_recovery as recovery
c=read(sys.argv[1]);control.append(c,'ACTOR_BEGIN',actor_id='synthetic-binder',role='bind',owner=identity())
before=dict(boot_id=identity()['boot_id'],global_oom_kill=1);after=dict(before,global_oom_kill=2)
recovery.record_wait_failure(c,SafetyError('Global/unattributed OOM activity'),dict(reference=before,sample=lambda:after))
control.append(c,'ACTOR_END',actor_id='synthetic-binder',role='bind',owner=identity(),outcome='FAILED')
"""
    subprocess.run([sys.executable,'-B','-c',code,str(path)],check=True)
    failed=control.append(c,'LAUNCH_TERMINAL',actor_id=aid,outcome='FAILED',returncode=1)
    rejection_checks=[]
    def denied(name,fn):
        try:fn()
        except (IntegrityError,SafetyError):rejection_checks.append(name)
        else:raise AssertionError('Unsafe condition accepted: '+name)
    actual_rows=control.journal(c);state=replay(c['ledger_root']);plan=recovery.plan(c)
    fake_live=dict(kind='ACTOR_BEGIN',evidence=dict(actor_id='live',role='bind',owner=identity()))
    denied('live_administrative_process',lambda:processes(c,actual_rows+[fake_live],None))
    stop=dict(kind='SESSION_TERMINAL',evidence=dict(resume_allowed=False),sequence=state['sequence']+1,event_sha256='unapproved')
    denied('genuine_scientific_stop',lambda:prior_stops(c,dict(state,events=state['events']+[stop])))
    artifact=Path(json.loads(Path(plan['bindings']['preservation']['path']).read_text().splitlines()[0])['path'])
    saved=artifact.read_bytes()
    try:
        artifact.write_bytes(saved+b'changed')
        denied('historical_evidence_changed',lambda:history(c,plan,state))
    finally:artifact.write_bytes(saved)
    from tools.final_grid_resumable_v1 import safety
    expired=root/'expired-deadline.json';create(expired,dict(campaign_end_utc='2000-01-01T00:00:00+00:00',stage_end_utc={}))
    denied('absolute_deadline_expired',lambda:safety.reserve(dict(c,deadline_lineage=str(expired)),4700))
    from tools.final_grid_travel_v1.clearance import idle_lock
    with idle_lock(Path(c['ledger_root'])/'.launch.lock'):
        with patch('tools.final_grid_travel_v1.startup_recovery.subprocess.run',return_value=subprocess.CompletedProcess([],1,'','synthetic qualification failure')):
            denied('failed_fresh_qualification',lambda:recovery.reconcile(c,ignore_actor='no-current-actor'))
    require(not any(r['kind']=='STARTUP_RECOVERY' for r in control.journal(c)),'Failed qualification granted recovery')
    raw=command('cli','resume',path,'--disposable')
    require(raw['returncode']!=0 and 'Unrecovered administrative startup failure' in raw['stderr'],'Direct resume bypassed startup guard')
    # The production-intended same launcher must reconcile the dead parent,
    # fresh-qualify, bind, and run only inert disposable routing identities.
    r=launch(path);require(r['returncode']==0,'Corrected reusable launch failed: '+str(r))
    wait_for((root/'before.ready').exists,seconds=40)
    require(summary(c['ledger_root'])['counts']==baseline['counts'],'Recovery consumed an identity before controller claim')
    rows=control.journal(c);receipts=[r for r in rows if r['kind']=='STARTUP_RECOVERY'];require(len(receipts)==1,'Missing/duplicate recovery receipt')
    proof=read(receipts[0]['evidence']['proof_path']);require(proof['fresh_qualification'] and proof['actor_ids']==[aid] and proof['failure_sha256s']==[failed['sha256']],'Wrong recovery proof')
    require(not any(r['kind']=='ACTOR_END' and r['evidence']['actor_id']==aid for r in rows),'Missing historical outcome fabricated')
    # Graceful pause drains at the existing claim boundary and independent
    # shutdown confirmation still refuses clearance while the controller lives.
    pause(path);require(command('confirm',path)['returncode']!=0,'Premature shutdown clearance accepted')
    (root/'before.release').write_text('release');paused=await_pause(path)
    require(paused['safe_to_shutdown'],'No safe shutdown proof')
    (root/'mode').write_text('normal')
    r=launch(path);require(r['returncode']==0,'Reusable resume failed: '+str(r))
    t=wait_for(lambda:done(c),seconds=60);require(t['status']=='FINITE_CAMPAIGN_ACCOUNTED','Inert continuation failed')
    require(len([r for r in control.journal(c) if r['kind']=='STARTUP_RECOVERY'])==1,'Recovery repeated after resume')
    claims=[e['unit_id'] for e in replay(c['ledger_root'])['events'] if e['kind']=='UNIT_INTENT'];require(len(claims)==len(set(claims)),'Identity retry')
    qreceipt=Path(read(proof['qualification_path'])['tests'][0]['receipt_path']);saved=qreceipt.read_bytes()
    try:
        qreceipt.write_bytes(saved+b'changed')
        denied('qualification_evidence_changed',lambda:recovery.accepted(c,control.journal(c)))
    finally:qreceipt.write_bytes(saved)
    return dict(status='PASS',rejection_checks=rejection_checks,fixture_root=str(root),receipt=receipts[0],proof=proof,final_ledger=summary(c['ledger_root']),safe_pause_resume=True,no_fabricated_actor_end=True,claims_unique=True)

if __name__=='__main__':
    suite=unittest.defaultTestLoader.loadTestsFromTestCase(ClassifierTests);result=unittest.TextTestRunner(verbosity=2).run(suite)
    require(result.wasSuccessful(),'Classifier rejection tests failed')
    r=integration();create(ASSESSMENT/('FOCUSED_ACCEPTANCE-'+digest(implementation)[:12]+'-'+TESTROOT.name.rsplit('-',1)[-1]+'.json'),dict(status='PASS',implementation=implementation,classifier_tests=result.testsRun,integration=r,production_identities_consumed=0,production_learner_fits=0,real_host_qualification_performed=False))
    print(json.dumps(dict(status='PASS',tests=result.testsRun,fixture_root=str(TESTROOT))))
