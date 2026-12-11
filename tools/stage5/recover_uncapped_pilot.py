#!/usr/bin/env python3
"""One authorized diagnostic retry per original failure; never alter original evidence."""
from pathlib import Path
from collections import Counter
import argparse,fcntl,importlib.util,os,shutil,subprocess,sys,time
from string_isonoise.io import read_json
from string_isonoise.stage4.common import atomic,digest,hashes,now
from string_isonoise.experiment.runner import source_identity,fingerprint,run_unit,load_training
from string_isonoise.experiment.audited_unit import verify
from string_isonoise.runtime_environment import current_environment
ROOT=Path(__file__).resolve().parents[2];BASE=ROOT/'results/stage5/g2f600';ORIGINAL=BASE/'uncapped-pilot-experiment';OUT=BASE/'uncapped-recovery';RETRY=BASE/'uncapped-pilot-retry-once'
def read(p):return read_json(Path(p))
def auditor():
    s=importlib.util.spec_from_file_location('independent_auditor',ROOT/'tools/stage5/audit_g2f600_pilot.py');m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m

def preserve_check():
    saved=read(OUT/'preservation.json')
    assert source_identity()==saved['source_sha256'],'Frozen implementation changed'
    for folder,key in [(ORIGINAL,'original_experiment'),(BASE/'uncapped-pilot-preparation','preparation'),(BASE/'uncapped-pilot-noise-manifests','noise')]:assert hashes(folder)==saved[key],str(folder)
    snap=read(BASE/'uncapped-pilot-preparation/input-snapshot.json')
    assert hashes(ROOT/'results/stage4')==snap['stage4']
    for name,expected in snap['stage5'].items():assert hashes(BASE/name)==expected,name
    for repo,files in snap['original_repositories'].items():
        for name,expected in files.items():assert digest(Path(repo)/name)==expected,(repo,name)
    assert current_environment()==read(BASE/'uncapped-pilot-preparation/protocol-receipt.json')['environment']

def retry_rows(inventory,retry_root):
    result=[]
    assert len({r['original_id'] for r in inventory})==len(inventory)
    for r in inventory:
        if r['outcome']=='completed':continue
        original=r['settings'];token=fingerprint(dict(original_id=r['original_id'],attempt=1,protocol='diagnostic-one-retry-v1'))
        settings={**original,'unit_output':str(retry_root/'raw'/token)}
        assert Path(settings['unit_output']).resolve()!=Path(original['unit_output']).resolve()
        result.append(dict(original_id=r['original_id'],original_result=str(Path(original['unit_output'])/'result.json'),original_result_sha256=r['result_sha256'],original_receipt_sha256=r['receipt_sha256'],original_failure=r['outcome'],attempt=1,retry_id=token,settings=settings,settings_sha256=fingerprint(settings)))
    return result

def validate_mapping(rows,inventory):
    failures={r['original_id']:r for r in inventory if r['outcome']!='completed'}
    assert len(rows)==len(failures) and {r['original_id'] for r in rows}==set(failures)
    assert len({r['retry_id'] for r in rows})==len(rows)
    for r in rows:
        old=failures[r['original_id']];assert r['attempt']==1 and r['original_failure']==old['outcome']
        assert {k:v for k,v in r['settings'].items() if k!='unit_output'}=={k:v for k,v in old['settings'].items() if k!='unit_output'}
        assert r['settings_sha256']==fingerprint(r['settings'])
        assert r['original_result_sha256']==old['result_sha256'] and r['original_receipt_sha256']==old['receipt_sha256']
        assert Path(r['settings']['unit_output']).resolve()!=Path(old['settings']['unit_output']).resolve()

def prepare():
    preserve_check();assert read(OUT/'original-independent-audit.json')['verdict']=='PASS'
    inventory=read(OUT/'original-inventory.json')['rows'];rows=retry_rows(inventory,RETRY);validate_mapping(rows,inventory)
    assert len(rows)==129 and Counter(r['original_failure'] for r in rows)=={'OracleExecutionTimeout':81,'timeout':48}
    assert not (OUT/'retry-plan.json').exists(),'Plan already frozen; use run'
    protocol=dict(recorded=now(),authorization='Current direct researcher instruction authorizes exactly one diagnostic retry of every originally unsuccessful unit; post-hoc sensitivity only, no primary-policy substitution',attempts_per_failed_unit=1,expected_units=len(rows),unit_timeout_seconds=600,oracle_timeout_seconds=2,c_grace_seconds=2,source_sha256=source_identity(),environment=current_environment(),original_inventory_sha256=digest(OUT/'original-inventory.json'),original_audit_sha256=digest(OUT/'original-independent-audit.json'),original_protocol_sha256=digest(BASE/'uncapped-pilot-preparation/protocol-receipt.json'),output=str(RETRY),selection_policy='Original remains primary; adopting retry-inclusive selection requires separate researcher decision',on_interruption='Reuse verified terminal retry receipts only; preserve unreceipted partial attempts and stop for explicit recovery, never silently execute a second retry')
    atomic(OUT/'retry-protocol.json',protocol);atomic(OUT/'retry-plan.json',dict(protocol_sha256=digest(OUT/'retry-protocol.json'),rows=rows))
    atomic(OUT/'retry-resource-check.json',dict(recorded=now(),disk_free=shutil.disk_usage(ROOT).free,memory=subprocess.check_output(['free','-b'],text=True),load_average=os.getloadavg()))
    print('Frozen one-time retry plan',len(rows),flush=True)

def diagnose():
    from string_isonoise.oracle.trusted_oracle import QuixBugsOracle
    from string_isonoise.exceptions import OracleExecutionTimeout
    assert not (OUT/'timeout-diagnosis.json').exists(),'Diagnostic evidence already exists'
    rows=read(OUT/'original-inventory.json')['rows'];failures=[];unique={};training={}
    for row in rows:
        if row['outcome']=='completed':continue
        u=row['settings'];p=Path(u['unit_output']);r=read(p/'result.json');receipt=read(p/'receipt.json')
        record=dict(original_id=row['original_id'],subject=u['subject_key'],N=u['N'],D=u['D'],rate=u['rate'],seed=u['seed'],outcome=r['outcome'],runtime_seconds=r['runtime_seconds'],supervisor_elapsed=receipt['elapsed_seconds'],exit_code=receipt['worker_exit_code'],log_sha256=digest(p/'worker.log'),log_bytes=(p/'worker.log').stat().st_size,artifacts=sorted(receipt['artifacts']))
        if r['outcome']=='OracleExecutionTimeout':
            if u['subject_key'] not in training:training[u['subject_key']]=load_training(u)
            evidence,context=training[u['subject_key']];x=tuple(r['input'])
            held=__import__('string_isonoise.io',fromlist=['read_labels']).read_labels(p/'validation.jsonl') if (p/'validation.jsonl').exists() else {}
            record.update(input=r['input'],role=r['implementation_role'],watchdog_seconds=r['timeout_seconds'],in_clean_training=x in evidence.T,in_heldout_validation=x in held,reason=r['reason'])
            key=(u['subject_key'],r['implementation_role'],x);unique.setdefault(key,u)
        else:
            assert r['outcome']=='timeout' and receipt['timeout_seconds']==600 and receipt['elapsed_seconds']>=600 and receipt['worker_exit_code']==-9
            record['confirmed_phase_boundary']='After validation saved, before method datasets saved' if (p/'validation.jsonl').exists() and not (p/'NC.jsonl').exists() else 'Not identifiable from saved artifacts'
            record['limitation']='Empty worker log contains no stack/phase telemetry. Cannot distinguish disagreement/repeated correction/Random/oracle time or attribute to system load.'
        failures.append(record)
    probes=[]
    # One bounded execution per distinct recorded subject/role/input, separate from unit retries.
    for (subject,role,x),u in unique.items():
        oracle=QuixBugsOracle(Path(u['benchmark']),u['subject'],timeout_seconds=2);start=time.monotonic()
        try:
            value=oracle.run(role,x);outcome='returned';detail=repr(value)
        except OracleExecutionTimeout as exc:outcome='OracleExecutionTimeout';detail=str(exc)
        probes.append(dict(subject=subject,role=role,input=list(x),outcome=outcome,detail=detail,elapsed_seconds=time.monotonic()-start))
    distribution=Counter((r['subject'],r['outcome']) for r in failures)
    atomic(OUT/'timeout-diagnosis.json',dict(recorded=now(),failures=failures,distribution=[dict(subject=s,outcome=o,count=n) for (s,o),n in sorted(distribution.items())],single_input_probes=probes,probe_policy='Exactly one direct bounded 2-second execution per distinct recorded subject/role/input; diagnostic only, never a unit recovery or label replacement',interpretation='Recursive LCS has branching exponential worst-case cost. Small-input lcs_length uses bounded nested loops. Python watchdog includes spawned-child startup; isolated timeout does not prove nontermination. Original phase timing/system telemetry is absent.'))
    print('Diagnosed',len(failures),'failures;',len(probes),'distinct bounded probes',flush=True)

def run():
    RETRY.mkdir(exist_ok=True)
    with (ORIGINAL/'.workflow.lock').open('r') as original_lock,(RETRY/'.workflow.lock').open('a') as lock:
        fcntl.flock(original_lock,fcntl.LOCK_EX|fcntl.LOCK_NB);fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        preserve_check();plan=read(OUT/'retry-plan.json');protocol=read(OUT/'retry-protocol.json')
        assert digest(OUT/'retry-protocol.json')==plan['protocol_sha256']
        rows=plan['rows'];validate_mapping(rows,read(OUT/'original-inventory.json')['rows'])
        assert protocol['unit_timeout_seconds']==600 and protocol['source_sha256']==source_identity()
        tests=(OUT/'full-regression-before.log').read_text();assert __import__('re').search(r'\d+ passed',tests) and 'failed' not in tests and 'skipped' not in tests
        for row in rows:
            target=Path(row['settings']['unit_output']);assert target==RETRY/'raw'/row['retry_id']
            assert not any(p.is_symlink() for p in [target,*target.parents]),'Symlink in retry output path'
        invocation=now().replace(':','-');atomic(RETRY/f'invocation-{invocation}.json',dict(started=now(),protocol_sha256=plan['protocol_sha256'],plan_sha256=digest(OUT/'retry-plan.json'),orchestrator_sha256=digest(__file__),pid=os.getpid()))
        outcomes=[]
        for i,r in enumerate(rows):
            atomic(RETRY/'progress.json',dict(status='RUNNING',updated=now(),planned=len(rows),terminal=i,active_original_id=r['original_id'],outcomes=dict(Counter(outcomes))))
            result=run_unit(r['settings'],600);outcomes.append(result['outcome'])
            print('RETRY',i+1,len(rows),r['original_id'],result['outcome'],flush=True)
        atomic(RETRY/'progress.json',dict(status='EXECUTION_FINISHED',updated=now(),planned=len(rows),terminal=len(rows),outcomes=dict(Counter(outcomes))))
        audit_retries();preserve_check()
        atomic(OUT/'preservation-after.json',dict(verdict='PASS',checked=now(),original_experiment_unchanged=True,stage4_and_clean_screening_unchanged=True,source_sha256=source_identity()))
        subprocess.run([sys.executable,str(ROOT/'tools/stage5/analyse_uncapped_recovery.py')],cwd=ROOT,check=True)
        env=dict(os.environ,QUIXBUGS_PATH='/home/thilina-jayaranga/Documents/QuixBugs')
        with (OUT/'full-regression-after.log').open('w') as stream:subprocess.run([sys.executable,'-m','pytest','-q','-rs'],cwd=ROOT,env=env,stdout=stream,stderr=subprocess.STDOUT,check=True)
        atomic(RETRY/'completion.json',dict(status='INDEPENDENTLY_AUDITED',completed=now(),audit_sha256=digest(OUT/'retry-independent-audit.json'),original_unchanged=True))
        subprocess.run([sys.executable,str(ROOT/'tools/stage5/analyse_uncapped_recovery.py')],cwd=ROOT,check=True)

def audit_retries():
    plan=read(OUT/'retry-plan.json');rows=plan['rows'];validate_mapping(rows,read(OUT/'original-inventory.json')['rows']);m=auditor();paired={};cache={};training={};checked=[]
    assert len(rows)==129 and len(list((RETRY/'raw').iterdir()))==129
    for row in rows:
        assert digest(row['original_result'])==row['original_result_sha256']
        assert digest(Path(row['original_result']).parent/'receipt.json')==row['original_receipt_sha256']
        r=m.audit_unit(row['settings'],paired,cache,training)
        r.update(original_id=row['original_id'],original_failure=row['original_failure'],attempt=1,retry_id=row['retry_id'],scientific_settings_identical=True)
        checked.append(r)
    atomic(OUT/'retry-independent-audit.json',dict(verdict='PASS',completed=now(),planned=129,checked=len(checked),outcomes=dict(Counter(r['outcome'] for r in checked)),protocol_sha256=digest(OUT/'retry-protocol.json'),plan_sha256=digest(OUT/'retry-plan.json'),auditor_sha256=digest(ROOT/'tools/stage5/audit_g2f600_pilot.py'),orchestrator_sha256=digest(__file__),rows=checked,scope='Original-to-retry settings equivalence, hashed receipts, reconstructed successful noise/trace/query/recovery evidence; failure outcomes retained. No claim to rerun all original executables in the auditor.'))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['prepare','diagnose','run','audit','preserve']);args=p.parse_args()
    {'prepare':prepare,'diagnose':diagnose,'run':run,'audit':audit_retries,'preserve':preserve_check}[args.action]()
