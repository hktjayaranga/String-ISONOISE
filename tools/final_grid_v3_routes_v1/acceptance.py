"""Independent reconstruction of archived integration and preservation evidence."""
import argparse
import json
import tarfile
from pathlib import Path
from tools.final_grid_v2.common import read,sha,require,check_artifacts
from tools.final_grid_v2.evidence_store import create
from .route_check import routes

def main():
    p=argparse.ArgumentParser()
    for key in ('implementation','integration','baseline','output'):p.add_argument('--'+key,required=True)
    a=p.parse_args();report=read(a.integration)
    require(report['status']=='PASS' and report['authorization_functions_mocked'] is False,'Integration incomplete')
    require(report['tested_implementation_sha256']==sha(a.implementation),'Tests from another implementation')
    check_artifacts(read(a.implementation));check_artifacts(read(a.baseline)['files'])
    archive=report['archive'];require(sha(archive['path'])==archive['sha256'],'Archived evidence changed')
    with tarfile.open(archive['path'],'r:gz') as tar:
        def obj(name):return json.load(tar.extractfile('disposable/'+name))
        runtime=obj('success/bindings/one/RUNTIME_CAMPAIGN.json')
        manifest=obj('success/remaining_manifest.json');ids=manifest['unit_ids']
        require(len(ids)==4 and all(u.startswith('routing-fixture-') for u in ids),'Wrong disposable identities')
        recon=obj('success/epoch/final_reconciliation.json')
        require(recon['counts']=={'VERIFIED_SUCCESS':4} and recon['status']=='PASS','Unverified positive outcomes')
        stages=[]
        for member in tar.getnames():
            if member.startswith('disposable/success/epoch/events/') and member.endswith('.json'):
                row=json.load(tar.extractfile(member))
                if row['kind']=='STAGE_START':stages.append(row)
        require(len(stages)==2,'Stage transition not exercised')
        require(obj('success/qualification.json')['qualifier_version']=='qualification-only-noswap-1.0.0','Approved OOM qualifier not used')
        from tools.final_grid_oom_v1.probe import prove_oom
        oom=obj('success/local_oom.json')
        require(prove_oom(oom)==oom['oom_proof'] and oom['oom_proof']['passed'],'Strict OOM receipt validation not exercised')
        for uid in ids:
            admin='success/epoch/units/'+uid+'/'
            require(obj(admin+'disposition.json')['status']=='VERIFIED_SUCCESS','Missing disposition')
            ap=obj(admin+'audit_process.json');audit=obj(admin+'audit.json')
            require(ap['status']=='COMPLETED' and ap['returncode']==0 and ap['cleanup_confirmed'] and audit['status']=='PASS','Verifier process not successful')
            require('tools.final_grid_v3_routes_v1.verification' in ap['argv'],'Wrong verifier subprocess')
            require(obj(admin+'worker_entered.json')['worker']['pid']>0,'No actual guarded worker entry')
            require(obj('success/scientific/'+uid+'/inert_worker_entry.json')['scientific_worker_called'] is False,'Science invoked')
        require(obj('invalid-evidence/epoch/campaign_terminal.json')['status']=='INDEPENDENT_VERIFICATION_FAILURE','Invalid evidence did not stop')
        require(obj('invalid-evidence/epoch/final_reconciliation.json')['counts']=={'VERIFIED_SUCCESS':1,'COMPLETED_UNVERIFIED':1,'UNATTEMPTED':2},'Wrong incomplete inventory')
        require(obj('worker-crash/epoch/units/routing-fixture-0/audit.json')['status']=='STOP','Crash failure audit missing')
    expected={'runtime-model','runtime-boot_id','runtime-consent_sha256','runtime-qualification_sha256','v2-consent','implementation','scope','environment','excluded','real-production-id','consumed','stale-qualification','unsafe-resources','duplicate-binding','legacy-oom-qualifier','swap-enabled-oom-proof'}
    require(expected<=set(report['negative_cases']) and all(v['status']=='REJECTED' for v in report['negative_cases'].values()),'Negative coverage incomplete')
    require(report['duplicate']['returncode']!=0,'Duplicate execution accepted')
    require(report['scientific_worker_called'] is False and report['learner_fits']==0 and report['production_identities_consumed']==0,'Scientific boundary violated')
    create(a.output,dict(status='PASS',scope='INDEPENDENT_ARCHIVED_ROUTING_ACCEPTANCE_NOT_LIVE_HOST_READINESS',
        implementation_sha256=sha(a.implementation),integration_sha256=sha(a.integration),baseline_sha256=sha(a.baseline),
        preserved_file_count=len(read(a.baseline)['files']),archive=archive,route_compatibility='PASS',routes=routes(),
        multi_unit_disposable_status='FINITE_CAMPAIGN_ACCOUNTED',successful_inert_units=4,stages=2,
        negative_authorization_cases=len(report['negative_cases']),corruption_stop_confirmed=True,crash_stop_confirmed=True,
        actual_kernel_qualification_run=False,production_authorization_recorded=False,final_units_executed=0,learner_fits=0))
    print(a.output)

if __name__=='__main__':main()
