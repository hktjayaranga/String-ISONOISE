"""Construct inert signed fixtures, strictly confined to /tmp; never real consent."""
from pathlib import Path
from tools.final_grid_v2.common import ROOT,read,sha,identity,require
from tools.final_grid_v2.evidence_store import create
from .domain import FIXTURE,VERSION,VERIFIER
from .consent import record,phrase

PARENT=ROOT/'assessments/rq2-rq4-v3-verifier-representation-amendment-v1-20261126/continuation-v3-release3/CONSENT_CAMPAIGN_V3.json'

def build(root,corrupt=False,crash=False,wait_mode=None):
    root=Path(root).resolve();require(root.is_relative_to(Path('/tmp')),'Disposable root only')
    root.mkdir(parents=True,exist_ok=False); parent=read(PARENT)
    from tools.final_grid_v3.consent import validate_consent
    validate_consent(parent)
    files={r['path'] for r in read(parent['implementation'])}
    files.update(str(p.resolve()) for p in Path(__file__).parent.glob('*.py'))
    for p in Path(__file__).parent.glob('*.sh'):files.add(str(p.resolve()))
    implementation=[dict(path=p,sha256=sha(p)) for p in sorted(files)]
    c=dict(parent,authorization_domain=FIXTURE,routing_version=VERSION,verifier_module=VERIFIER,
           fixture_root=str(root),fixture_parent_campaign=str(PARENT),fixture_parent_sha256=sha(PARENT),
           output=str(root/'scientific'),epoch_root=str(root/'epoch'),consumed_root=str(root/'consumed'),
           study_lock=str(root/'study.lock'),runtime_bindings_root=str(root/'bindings'),
           fixture_host_snapshot=str(root/'host.json'),researcher_consent=str(root/'CONSENT.json'),
           consent_terms=str(root/'TERMS.json'),consent_request=str(root/'REQUEST.md'),
           approval=str(root/'pending-approval.json'),host_qualification=str(root/'qualification.json'),
           approval_template=str(root/'template.json'))
    Path(c['output']).mkdir();Path(c['consumed_root']).mkdir()
    fixtures=read(ROOT/'assessments/rq2-rq4-v3-verifier-representation-amendment-v1-20261126/REAL_FORMAT_INTEGRATION_RELEASE2.json')['successful']
    units=[];subjects=[];packages=[];sources={};source_hashes={}
    for i,r in enumerate(fixtures):
        folder=Path(r['source']);request=read(folder/'request.json');row=read(folder/'result.json')
        uid='routing-fixture-'+str(i)
        units.append(dict(unit_id=uid,family=row['family'],subject_id=row['subject_id'],seed=row['seed'],rate=row['requested_rate'],N=30,D=22,conditions=['NC','RND','SISON','FULL']))
        subjects.append(request['subject']);packages.append(dict(family=row['family'],subject_id=row['subject_id'],**{k:request[k] for k in ('receipt','evidence','validation','build')}))
        sources[uid]=str(folder);source_hashes[uid]=sha(folder/'result.json')
    c.update(fixture_sources=sources,fixture_source_hashes=source_hashes)
    if corrupt:c['fixture_corrupt_unit']=units[1]['unit_id']
    if crash:c['fixture_crash_unit']=units[0]['unit_id']
    values=dict(implementation=implementation,cohort=dict(subjects=subjects),production_dataset=dict(subjects=packages),
        unit_manifest=dict(units=units,unit_count=len(units)),remaining_manifest=dict(unit_ids=[u['unit_id'] for u in units],units=units,unit_count=len(units)),
        history_inventory=dict(units=[dict(u,status='UNATTEMPTED') for u in units],counts={'UNATTEMPTED':len(units)}),
        stage_manifest=dict(stages=[dict(unit_count=2,unit_ids=[u['unit_id'] for u in units[:2]]),dict(unit_count=2,unit_ids=[u['unit_id'] for u in units[2:]])]),
        historical_fingerprints=dict(files=[]),acceptance_receipt=dict(status='PASS',evidence_kind='SYNTHETIC_NOT_PRODUCTION_ACCEPTANCE'))
    from .resource_wait import POLICY
    values.update(resource_wait_policy=POLICY,deadline_lineage=dict(campaign_end_utc=None,stage_end_utc={}))
    for key,val in values.items():
        path=root/(key+'.json');create(path,val);c[key]=str(path)
    # Rebuild only the synthetic acceptance, never a production receipt.
    a=read(c['acceptance_receipt']);a['implementation_sha256']=sha(c['implementation'])
    Path(c['acceptance_receipt']).unlink();create(c['acceptance_receipt'],a)
    create(c['fixture_host_snapshot'],dict(boot_id=identity()['boot_id'],available_memory_bytes=100*1024**3,total_memory_bytes=100*1024**3,free_disk_bytes=100*1024**3,free_inodes=10000000,global_oom_kill=0))
    if wait_mode:
        healthy=read(c['fixture_host_snapshot']);low=dict(healthy,available_memory_bytes=1024**3)
        choices={'transient':[low,healthy], 'persistent':[low],
                 'critical':[dict(healthy,available_memory_bytes=1)],
                 'oom':[dict(healthy,global_oom_kill=1)],
                 'disk':[dict(healthy,free_disk_bytes=1),healthy],
                 'inode':[dict(healthy,free_inodes=1),healthy]}
        require(wait_mode in choices,'Unknown disposable scenario')
        c['fixture_wait_scenarios']={units[1]['unit_id']:choices[wait_mode]}
    tests=[]
    for name in ['normal','timeout','local_oom','nested_setsid_cleanup','systemd_main_death_cleanup','service_policy','detached_service_completion']:
        path=root/(name+'.json')
        value=dict(evidence_kind='SYNTHETIC_RECEIPT_VALIDATION_ONLY_NOT_A_HOST_TEST')
        if name=='local_oom':
            from tools.final_grid_oom_v1.probe import prove_oom
            before={'memory.swap.max':'0','parent_swap_max':'max','memory.max':str(64*1024**2),'memory.swap.current':'0',
                    'events':dict(oom=0,oom_kill=0),'cgroup_events':dict(populated=0)}
            import copy
            after=copy.deepcopy(before);after['events']=dict(oom=1,oom_kill=1)
            value.update(status='PROCESS_FAILED',returncode=-9,cleanup_confirmed=True,reap_confirmed=True,
                         resource_before=before,resource_after=after,
                         host_before=dict(boot_id='SYNTHETIC_BOOT',global_oom_kill=0),host_after=dict(boot_id='SYNTHETIC_BOOT',global_oom_kill=1))
            value['oom_proof']=prove_oom(value)
        create(path,value)
        tests.append(dict(test=name,passed=True,receipt_path=str(path),receipt_sha256=sha(path)))
    create(c['host_qualification'],dict(status='PASS',scope='DISPOSABLE_HOST_QUALIFICATION',qualifier_version='qualification-only-noswap-1.0.0',evidence_kind='SYNTHETIC_RECEIPT_VALIDATION_ONLY_NOT_A_HOST_TEST',
        boot_id=identity()['boot_id'],implementation_sha256=sha(c['implementation']),controls_sha256=sha(c['execution_controls']),environment_sha256=c['environment_sha256'],tests=tests))
    template=dict(disposable_only=True,bindings={k:dict(path=v) for k,v in c.items() if isinstance(v,str) and Path(v).is_file()},decisions=[],batches=[])
    template['bindings']['campaign']=dict(path=str(root/'CAMPAIGN.json'))
    # Self/consent/request/output placeholders are not extra execution bindings.
    for k in ('consent_terms','consent_request','researcher_consent','approval_template'):template['bindings'].pop(k,None)
    create(c['approval_template'],template);create(root/'CAMPAIGN.json',c)
    terms=dict(model='scientific-consent-runtime-binding-v3',campaign=c,
        bindings={k:dict(path=v,sha256=sha(v)) for k,v in c.items() if isinstance(v,str) and Path(v).is_file() and k not in {'consent_terms','consent_request','researcher_consent','approval','host_qualification'}},
        invariants=dict(decisions='D1-D7',memory_management='GC_ONLY',retries=False,substitutions=False))
    create(c['consent_terms'],terms)
    Path(c['consent_request']).write_text('DISPOSABLE ONLY\nCONSENT_TERMS_SHA256: '+sha(c['consent_terms']))
    evidence=root/'SYNTHETIC_ATTESTATION.txt';evidence.write_text(phrase(c['consent_request'],disposable_only=True)+'\nSynthetic Fixture Researcher')
    record(root/'CAMPAIGN.json',evidence,'Synthetic Fixture Researcher')
    return root/'CAMPAIGN.json'
