"""Same phase authorization at the real worker boundary, without loading held-out data."""
from pathlib import Path
from .common import *
from .manifest import job_id
from tools.full_rq1_stage_c3_v1.contract import input_identity


def verify_worker_gate(settings,settings_path,*,require_inflight=True):
    context=settings['authorization_context'];a=load(context['authorization_path']);c=context['contract']
    subject=settings['source']['canonical_identity'];rate=settings['rate'];seed=settings['seed']
    arm=next((arm for arm,r in ARMS if r==rate),None)
    require(arm is not None and seed in SEEDS and a.get('phase') in {'PILOT','FULL'} and
            a.get('status')=='APPROVED_CAMPAIGN_PHASE' and a.get('researcher_name') and a.get('review_date') and
            a.get('manifest_sha256')==settings['manifest_sha256'] and
            a.get('implementation_list_sha256')==digest(implementation()) and
            a.get('confirmation')==f"I authorize only the exact {a['phase']} jobs and resource policy bound to campaign manifest {settings['manifest_sha256']}; no automatic retry or scientific changes." and
            a.get('worker_contracts_sha256',{}).get(subject)==digest(c), 'Worker phase/contract approval missing')
    root=Path(a['output_root']);run=root/'runs'/job_id(subject,seed,arm)
    require(settings['run_id']==run.name and run/'worker_settings.json'==Path(settings_path) and
            settings['source_attempt']==str(run/'source') and settings['working_copy']==str(run/'working_copy') and
            settings['output']==str(run/'worker_output') and run.name in a['permitted_job_ids'], 'Worker attempt scope changed')
    require(c['source']==settings['source'] and c['allowed_characters']==settings['allowed_characters'] and
            c['upstream_sha256']==settings['upstream_sha256'] and sha(settings['training_cases'])==c['training_sha256'],
            'Worker source/training/learner contract changed')
    require(set(c).isdisjoint({'validation','validation_path','validation_labels'}) and
            settings['split']['validation_input_sha256']==c['validation_input_sha256'] and
            settings['split']['training_input_sha256']==c['training_input_sha256'] and
            input_identity(settings['f'])==settings['split']['protected_input_sha256'], 'Worker isolation/protection mismatch')
    p=load(bound(c['resource_policy']))
    require(a['resource_policy_sha256']==c['resource_policy']['sha256'] and
            settings['call_resources']==__import__('tools.full_rq1_campaign_v2.executor',fromlist=['resources']).resources(p,c['host_binding'],'call',run_dir=run if settings['source'].get('benchmark_family','QuixBugs')!='QuixBugs' else None), 'Worker resource policy changed')
    from string_isonoise.randomness import derive_seed
    require(settings['noise_seed']==(derive_seed(seed,'rq1-online',subject,rate) if rate else None), 'Worker noise stream changed')
    for path,fingerprint in c['dependencies'].items():require(sha(path)==fingerprint,'Worker shared dependency changed')
    from .ledger import replay
    rows=replay(root/'outcomes.jsonl')
    require(sum(r['event']=='START' and r['job_id']==run.name for r in rows)==1 and
            (not require_inflight or not any(r['event']=='TERMINAL' and r['job_id']==run.name for r in rows)),
            'Worker missing unique in-flight campaign START')
    return True
