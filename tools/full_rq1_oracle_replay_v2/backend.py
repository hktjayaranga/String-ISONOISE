"""Metadata-only source qualification import, then unchanged V3 RealExecutor."""
from pathlib import Path
from tools.full_rq1_campaign_v3.common import load,new_json,sha,require
from tools.full_rq1_campaign_v3.executor import copy_exact
from .executor import RealExecutor
from tools.full_rq1_ivp_case_study_v1.profile import qualification,A


class ImportedQualificationExecutor:
    def __init__(self,m,p,root):
        self.m,self.p,self.root=m,p,Path(root)
        self.real=RealExecutor(m,p,root)

    def __call__(self,job,run_dir):
        if job['phase'] != 'QUALIFICATION_IMPORT_ONLY':
            result=self.real(job,run_dir)
            from tools.full_rq1_campaign_v3_native_qualification_v1.support import contains
            certificate=load(load(A/'COHORT_QUALIFICATION_MANIFEST.json')['certificate']['path'])
            pairs=[load(path) for path in sorted((Path(run_dir)/'source/calls').glob('*/pair_result.json'))]
            require(all(contains(row['input'],certificate['language']) for row in pairs),
                    'Observed native source query outside accepted support certificate')
            new_json(Path(run_dir)/'native_support_runtime_reconciliation.json',
                     {'pairs':len(pairs),'all_within_certificate':True,
                      'maximum_query_length':max((len(row['input'][0]) for row in pairs),default=0)})
            return result
        q,_,_,_=qualification()
        require(job['arm']=='PREFLIGHT' and job['seed']==0, 'Unknown metadata job')
        folder=Path(run_dir)
        new_json(folder/'preflight_truth.json',q['preflight_truth'])
        for name in ('DATASET_ACCEPTANCE_PENDING.json','COHORT_ADMISSION_PENDING.json','COHORT_QUALIFICATION_MANIFEST.json'):
            copy_exact(A/name,folder/name,sha(A/name))
        new_json(folder/'qualification_import.json',{
            'kind':'IMPORTED_EXISTING_VERIFIED_SOURCE_TRUTH_NO_NEW_SOURCE_EXECUTION',
            'historical_truth':q['historical_source_preflight_truth'],
            'historical_inventory':q['historical_source_preflight_inventory'],
            'new_source_calls':0,'historical_learning_reuse':False})
        return {'status':'VERIFIED_PREFLIGHT','metrics':None,'metadata_import_only':True,
                'new_source_calls':0,'qualification_sha256':self.m['qualification']['sha256']}
