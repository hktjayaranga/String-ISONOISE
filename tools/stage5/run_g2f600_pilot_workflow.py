#!/usr/bin/env python3
"""Locked sequential authorized pilot with durable progress and post-run audit.

Resume by rerunning this script. Receipted units are checked and reused; incomplete
unreceipted units require explicit recovery and are never silently restarted.
"""
from pathlib import Path
from collections import Counter
import fcntl,os,subprocess,sys,time
from string_isonoise.io import read_json
from string_isonoise.stage4.common import atomic,digest,now,hashes
from string_isonoise.experiment.runner import source_identity
from string_isonoise.experiment.audited_unit import verify
from string_isonoise.grammar2fix.dfa_adapter import verify_upstream
ROOT=Path(__file__).resolve().parents[2];BASE=ROOT/'results/stage5/g2f600';OUT=BASE/'uncapped-pilot-experiment'


def check_inputs():
    receipt=read_json(BASE/'uncapped-pilot-preparation/protocol-receipt.json')
    tooling=read_json(BASE/'uncapped-pilot-preparation/tooling-receipt.json')
    assert tooling['protocol_sha256']==digest(BASE/'uncapped-pilot-preparation/protocol-receipt.json')
    for name,expected in tooling['files'].items():assert digest(ROOT/name)==expected,name
    assert receipt['source_sha256']==source_identity(),'Source changed'
    for path,key in [(ROOT/'config/pilot.yaml','config_sha256'),(ROOT/'config/subjects_stage5_g2f600_pilot.yaml','subjects_sha256'),(BASE/'pilot-proposal.json','proposal_sha256'),(BASE/'uncapped-pilot-preparation/experiment-plan.json','plan_sha256'),(BASE/'corpus-report/clean-accepted-subjects.json','accepted_manifest_sha256')]:assert digest(path)==receipt[key],str(path)
    snapshot=read_json(BASE/'uncapped-pilot-preparation/input-snapshot.json')
    assert hashes(ROOT/'results/stage4')==snapshot['stage4']
    for folder,expected in snapshot['stage5'].items():assert hashes(BASE/folder)==expected,folder
    preserved=read_json(BASE/'uncapped-revision/preserved-inputs.json')
    for repo,files in preserved['original_repositories'].items():
        for name,expected in files.items():assert digest(Path(repo)/name)==expected,(repo,name)
    for name in ['core/detection_oracle.py','core/detection_features.py','core/mutation.py','core/disagreement.py','core/trusted_set.py','experiment/noise_injection.py']:
        assert digest(ROOT/'src/string_isonoise'/name)==preserved['source_before'][name],name
    verify_upstream()


def progress(units,status):
    counts=Counter();active=[]
    for u in units:
        p=Path(u['unit_output'])
        if (p/'receipt.json').exists():counts[read_json(p/'result.json')['outcome']]+=1
        elif (p/'settings.json').exists():active.append(dict(subject=u['subject_key'],N=u['N'],D=u['D'],seed=u['seed'],rate=u['rate'],path=str(p)))
    atomic(OUT/'progress.json',dict(status=status,updated=now(),planned=len(units),terminal=sum(counts.values()),unfinished=len(units)-sum(counts.values()),outcomes=dict(counts),active=active,supervisor_pid=os.getpid()))


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    with (OUT/'.workflow.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        check_inputs()
        smoke=read_json(BASE/'uncapped-pilot-smoke/independent-audit.json');assert smoke['verdict']=='PASS' and smoke['outcomes']=={'completed':8}
        tests=(BASE/'uncapped-pilot-preparation/full-regression-with-benchmarks.log').read_text();assert __import__('re').search(r'\d+ passed', tests) and 'failed' not in tests and 'skipped' not in tests
        units=read_json(BASE/'uncapped-pilot-preparation/experiment-plan.json')['units'];assert len(units)==2700
        for u in units:
            p=Path(u['unit_output'])
            if (p/'receipt.json').exists():verify(p,u,600)
        invocation=now().replace(':','').replace('.','-')
        log=OUT/('execution-'+invocation+'.log')
        command=[sys.executable,'experiments/select_parameters.py','--config','config/pilot.yaml','--subjects','config/subjects_stage5_g2f600_pilot.yaml']
        atomic(OUT/('invocation-'+invocation+'.json'),dict(started=now(),command=command,source_sha256=source_identity(),protocol_sha256=digest(BASE/'uncapped-pilot-preparation/protocol-receipt.json'),log=str(log)))
        with log.open('w') as stream:
            worker=subprocess.Popen(command,cwd=ROOT,stdout=stream,stderr=subprocess.STDOUT)
            try:
                while worker.poll() is None:
                    progress(units,'RUNNING')
                    try:worker.wait(timeout=20)
                    except subprocess.TimeoutExpired:pass
            except BaseException:
                worker.send_signal(__import__('signal').SIGINT)
                worker.wait()
                progress(units,'INTERRUPTED');raise
        progress(units,'EXECUTION_FINISHED' if worker.returncode==0 else 'EXECUTION_BLOCKED')
        assert worker.returncode==0,f'Runner exit {worker.returncode}; inspect {log}'
        commands=[['tools/stage5/audit_g2f600_pilot.py'],['tools/stage5/analyse_g2f600_pilot.py']]
        for i,cmd in enumerate(commands):
            with (OUT/f'postprocess-{i}.log').open('w') as stream:subprocess.run([sys.executable,*cmd],cwd=ROOT,stdout=stream,stderr=subprocess.STDOUT,check=True)
        check_inputs()
        atomic(OUT/'input-integrity-after.json',dict(verdict='PASS',checked=now(),source_sha256=source_identity(),stage4_unchanged=True,stage5_clean_evidence_unchanged=True))
        env=dict(os.environ,QUIXBUGS_PATH='/home/thilina-jayaranga/Documents/QuixBugs')
        with (OUT/'full-regression.log').open('w') as stream:subprocess.run([sys.executable,'-m','pytest','-q','-rs'],cwd=ROOT,env=env,stdout=stream,stderr=subprocess.STDOUT,check=True)
        subprocess.run([sys.executable,'tools/stage5/report_g2f600_pilot.py'],cwd=ROOT,check=True)
        progress(units,'AUDITED_FINISHED')
        print('Workflow completed; inspect independent audit and selection status',flush=True)

if __name__=='__main__':main()
