"""One bounded nine-unit panel collection. No workload at import or static inspection."""
import time,shutil
from pathlib import Path
from tools.full_rq1_campaign_v3.common import load,bound,sha,new_json,require,CampaignFatal
from tools.full_rq1_campaign_v3 import host
from tools.full_rq1_campaign_v3.adapters import SourcePair,compile_sources
from tools.full_rq1_campaign_v3.executor import resources,copy_exact
from . import certificates,validation


def prepare_plans(m,root):
    """Only after phase authorization in actual service; freeze ALL panels before labels."""
    cert=load(bound(m['certificate']))
    new_json(Path(root)/'prerequisite_snapshots.json',{'certificate_review':load(m['certificate_review']['path']),
             'regression_receipt':load(m['regression_receipt']['path'])})
    bundle={} 
    for s in m['subjects']:
        sid=s['canonical_identity'];proposed=list(validation.proposals(s))
        plan=validation.freeze(proposed,s,cert['subjects'][sid],certificates.exclusion_ids(s))
        bundle[sid]={'proposals':proposed,'plan':plan}
    new_json(Path(root)/'all_subject_plans.json',bundle)
    return bundle


class Backend:
    def __init__(self,m,p):self.m,self.p=m,p
    def __call__(self,job,folder):
        m,p=self.m,self.p;folder=Path(folder);sid=job['subject']
        require(job in m['plan']['preparation'],'Qualification job changed')
        s=next(s for s in m['subjects'] if s['canonical_identity']==sid)
        bundle=load(Path(m['output_root'])/'all_subject_plans.json');entry=bundle[sid];plan=entry['plan']
        cert=load(bound(m['certificate']))['subjects'][sid]
        require(plan==validation.freeze(entry['proposals'],s,cert,certificates.exclusion_ids(s)),'Frozen input-only plan changed')
        new_json(folder/'plan.json',plan)
        if len(plan['planned'])!=64:return {'status':'FAILED_VALIDATION_ADEQUACY','metrics':None,'failure':{'reason':'LESS_THAN64_ELIGIBLE_NO_REFILL'}}
        binding=m['host_binding'];before=host.prepare(binding,p);observations=[];build=None
        try:
            source=folder/'source';source.mkdir();suffix='.py' if s['benchmark_family']=='QuixBugs' else '.c'
            for role in ('buggy','golden'):copy_exact(s[role+'_program_path'],source/(role+suffix),s[role+'_sha256'])
            r=resources(p,binding,'call');deadline=time.monotonic()+p['run_wall_seconds']
            if suffix=='.c':
                build=compile_sources(s,source,r,deadline);new_json(source/'build_receipt.json',build)
                if build['status']!='BUILT':return {'status':'FAILED_COMPILATION','metrics':None,'failure':build}
            pair=SourcePair(s,source,r,deadline,build)
            for selected in plan['planned']:
                require(shutil.disk_usage(folder).free>=p['minimum_free_disk_bytes'],'Disk reserve failed')
                require(sum(x.stat().st_size for x in folder.rglob('*') if x.is_file())<=p['maximum_run_evidence_bytes'],'Evidence cap failed')
                raw=pair(tuple(selected['input']));observations.append(raw)
                new_json(folder/'observations'/f'{len(observations)-1:03d}.json',raw)
                if raw['outcome'] not in {'DEFINED_PASS','DEFINED_FAIL'}:break
            result=validation.admit(plan,observations);new_json(folder/'admission.json',result)
            if result['status']=='VERIFIED_VALIDATION':
                from .verification import verify_panel
                verified=verify_panel(s,folder,m,check_inventory=False);new_json(folder/'independent_panel.json',verified)
                data={'canonical_identity':sid,'validation':[{'input':r['input'],'input_sha256':r['input_sha256'],'label':r['outcome'].removeprefix('DEFINED_')} for r in observations],
                      'source_sha256':{r:s[r+'_sha256'] for r in ('buggy','golden')},'collection_path':str(folder),
                      'collection_manifest_path':m['_manifest_path'],'collection_manifest_sha256':m['_manifest_sha256'],'researcher_acceptance':'PENDING'}
                new_json(folder/'candidate_dataset.json',data)
            return {'status':result['status'],'metrics':None,'counts':result,'source_role_executions':sum(r['physical_execution_count'] for r in observations)}
        finally:
            try:
                after=host.readback(binding,p,require_empty=True);host.verify_snapshot(after,binding,p);host.finish(binding,p)
            except BaseException:
                try:host.abort_private(binding,p)
                finally:raise CampaignFatal('Qualification containment cleanup failed')
            new_json(folder/'host_receipt.json',{'before':before,'after':after,'cleanup_verified':True})
