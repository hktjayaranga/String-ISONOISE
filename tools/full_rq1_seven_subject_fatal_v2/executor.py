"""General real execution interface, reachable only through campaign authorization."""
from __future__ import annotations
import json
import shutil
import time
from pathlib import Path
from tools.full_rq1_campaign_v3.common import *
from tools.full_rq1_campaign_v3 import host
from tools.full_rq1_campaign_v3.adapters import SourcePair,valid_input,compile_sources
from tools.full_rq1_campaign_v3.supervision import run_process
from tools.full_rq1_seven_subject_v1.verification import raw_pairs,verify_completed
from .admission import SEAL
from tools.full_rq1_validation_v4.execution import build_c
from tools.full_rq1_stage_c3_v1.contract import FrozenSplit,input_identity

SOURCE_KEYS={'canonical_identity','benchmark_family','subject_identifier','domain','source_guards',
             'buggy_program_path','golden_program_path','buggy_sha256','golden_sha256',
             'python_execution','python_function','python_return_type','c_execution','output_contract'}


def copy_exact(src,dst,fingerprint):
    require(sha(src)==fingerprint,'Source changed during private copy')
    Path(dst).parent.mkdir(parents=True,exist_ok=True)
    with Path(src).open('rb') as source,Path(dst).open('xb') as out:shutil.copyfileobj(source,out)
    require(sha(dst)==fingerprint,'Private copied source changed')


def resources(policy,host_binding,leaf,*,run_dir=None):
    result={'cgroup_path':host_binding['leaf_cgroups'][leaf], 'per_call_wall_seconds':policy['source_call_wall_seconds'],
            'compiler_wall_seconds':policy['compiler_wall_seconds'],'whole_attempt_seconds':policy['run_wall_seconds'],
            'kill_grace_seconds':policy['cleanup_grace_seconds'],'address_space_bytes':policy['per_process_address_space_bytes'],
            'output_cap_bytes':policy['output_cap_bytes'],'file_cap_bytes':policy['file_cap_bytes'],
            'aggregate_memory_bytes':policy['aggregate_fixture_memory_bytes'],'max_pids':policy['aggregate_fixture_max_pids'],
            'call_cpu_soft_seconds':policy['source_call_cpu_soft_seconds'],'call_cpu_hard_seconds':policy['source_call_cpu_hard_seconds'],
            'compiler_cpu_soft_seconds':policy['compiler_cpu_soft_seconds'],'compiler_cpu_hard_seconds':policy['compiler_cpu_hard_seconds'],
            'diagnostic_address_space_bytes':policy.get('c_diagnostic_address_space_bytes')}
    if run_dir is not None:result['diagnostic_broker_root']=str(Path(run_dir)/'diagnostic_broker')
    return result


class RealExecutor:
    def __init__(self,manifest,policy,root):
        self.m,self.p,self.root=manifest,policy,Path(root)
        self.subjects={s['canonical_identity']:s for s in manifest['subjects']}

    def __call__(self,job,run_dir):
        result=self._execute(job,run_dir)
        from tools.full_rq1_seven_subject_fatal_v1.fingerprint import CATEGORY
        if result.get('failure_category')==CATEGORY:
            from .verification import finalized_proof
            subject=self.subjects[job['subject']]
            proof=finalized_proof(run_dir,job,subject,self.m,write=True)
            result=dict(result,failure_verification=proof,noise=proof['noise'],queries=proof['queries'])
        return result

    def _execute(self,job,run_dir):
        from tools.full_rq1_seven_subject_v1.admission import verify_replay_manifest
        from .admission import verify_execution_authority
        verify_replay_manifest(self.m)
        verify_execution_authority(self.m,job)
        import numpy as np
        s=self.subjects[job['subject']];p=self.p;run_dir=Path(run_dir)
        binding=self.m['host_binding'];before=host.prepare(binding,p);after=None
        try:
            source_dir=run_dir/'source';source_dir.mkdir()
            suffix='.py' if s['benchmark_family']=='QuixBugs' else '.c'
            for role in ('buggy','golden'):copy_exact(s[role+'_program_path'],source_dir/(role+suffix),s[role+'_sha256'])
            train=load(bound(s['training']));val=load(bound(s['validation']))
            bad=next((row for row in train['cases'] if not valid_input(tuple(row[0]),s['domain'],s.get('source_guards',{}))),None)
            if bad is not None:
                return {'status':'FAILED_SOURCE_PREFLIGHT','metrics':None,
                        'failure':{'stage':'TRAINING_ONLY_PREFLIGHT','source_outcome':'INVALID_INPUT','input':bad[0],
                                   'reason':'Required training input violates approved domain/serialization'}}
            build=None;call_resources=resources(p,binding,'call')
            deadline=time.monotonic()+p['run_wall_seconds']
            if s['benchmark_family']!='QuixBugs':
                require(p.get('c_sanitizer_resource_contract')=='APPROVED_CALIBRATED',
                        'Common C sanitizer/address-space calibration decision missing')
                build=compile_sources(s,source_dir,call_resources,deadline);new_json(source_dir/'build_receipt.json',build)
                if build['status']!='BUILT':raise CampaignFatal('Qualified-source compilation failed; environment review required')
            if job['phase']=='PREFLIGHT':
                pair=SourcePair(s,source_dir,call_resources,deadline,build)
                truth=[]
                for row in train['cases']:
                    if shutil.disk_usage(run_dir).free<p['minimum_free_disk_bytes']:raise CampaignFatal('Disk reserve exhausted')
                    if sum(x.stat().st_size for x in run_dir.rglob('*') if x.is_file()) > p['maximum_run_evidence_bytes']:
                        raise CampaignFatal('Shared evidence cap exhausted')
                    value=tuple(row[0]);raw=pair(value)
                    if raw['outcome'] not in {'DEFINED_PASS','DEFINED_FAIL'}:
                        return {'status':'FAILED_SOURCE_PREFLIGHT','metrics':None,'source_outcome':raw['outcome'],
                                'failure':{'stage':'TRAINING_ONLY_PREFLIGHT','source_outcome':raw['outcome'],
                                           'input':list(value),'input_sha256':input_identity(value),'reason':raw.get('reason')}}
                    truth.append({'input':list(value),'outcome':raw['outcome']})
                failing=[i for i,row in enumerate(truth) if row['outcome']=='DEFINED_FAIL']
                if not failing:return {'status':'FAILED_NO_DEFINED_FAIL_SEED','metrics':None}
                raw_pairs(source_dir,s,call_resources)
                chosen={str(seed):truth[int(np.random.RandomState(seed).choice(failing))]['input'] for seed in SEEDS}
                new_json(run_dir/'preflight_truth.json',{'truth':truth,'protected_by_seed':chosen,
                                                        'seed_rule':'PINNED_NUMPY_CHOICE_AFTER_RANDOMSTATE_SEED'})
                from tools.full_rq1_campaign_v3.domain import native_seed_support
                incompatible={seed:native_seed_support(value) for seed,value in chosen.items() if not native_seed_support(value)['compatible']}
                if incompatible:
                    new_json(run_dir/'native_seed_conflicts.json',incompatible)
                    return {'status':'FAILED_SOURCE_PREFLIGHT','metrics':None,
                            'failure':{'stage':'NATIVE_SEED_SERIALIZATION_PREFLIGHT','conflicts_by_seed':incompatible}}
                return {'status':'VERIFIED_PREFLIGHT','metrics':None}
            pref=self.root/'runs'/__import__('tools.full_rq1_campaign_v3.manifest',fromlist=['job_id']).job_id(s['canonical_identity'],0,'PREFLIGHT')
            require(load(pref/'terminal.json')['status']=='VERIFIED_PREFLIGHT' and
                    load(pref/'file_inventory.json')==inventory(pref),'Subject source preflight is not independently intact')
            f=load(pref/'preflight_truth.json')['protected_by_seed'][str(job['seed'])]
            split=FrozenSplit(val['validation'],[tuple(r[0]) for r in train['cases']],tuple(f))
            working=run_dir/'working_copy';working.mkdir();upstream={}
            for path,fingerprint in self.m['dependencies'].items():
                path=Path(path)
                if path.is_relative_to(Path(self.m['upstream_root'])):
                    relative=path.relative_to(self.m['upstream_root']);copy_exact(path,working/relative,fingerprint);upstream[str(relative)]=fingerprint
            train_copy=run_dir/'training_cases.json';copy_exact(s['training']['path'],train_copy,s['training']['sha256'])
            mirror=run_dir/'benchmark';mirror.mkdir()
            if s['benchmark_family']=='QuixBugs':
                suite=mirror/'json_testcases'/(s['subject_identifier']+'.json');suite.parent.mkdir()
                with suite.open('x') as stream:
                    for case in train['cases']:stream.write(json.dumps(case)+'\n')
            out=run_dir/'worker_output';out.mkdir()
            broker=None;learning_deadline=min(deadline,time.monotonic()+p['learning_wall_seconds_per_run'])
            if s['benchmark_family']!='QuixBugs':
                call_resources=resources(p,binding,'call',run_dir=run_dir)
                from tools.full_rq1_campaign_v3.diagnostic_broker import ControllerBroker
                broker=ControllerBroker(run_dir,s,build,call_resources,split.validation_ids,learning_deadline)
            settings={'source':{k:v for k,v in s.items() if k in SOURCE_KEYS},'training_cases':str(train_copy),
                      'working_copy':str(working),'benchmark':str(mirror),'source_attempt':str(source_dir),'output':str(out),
                      'call_resources':call_resources,'build':build,'split':split.worker_binding(),'seed':job['seed'],
                      'f':f,'rate':job['rate'],'noise_seed':job['noise_seed'],'run_id':job['job_id'],
                      'deadline':learning_deadline,'upstream_sha256':upstream,
                      'allowed_characters':s['allowed_characters'],'manifest_sha256':self.m['_manifest_sha256']}
            settings['authorization_context']={'authorization_path':self.m['_authorization_path'],
                                               'contract':self.m['worker_contracts'][s['canonical_identity']]}
            require(not {'validation','validation_acceptance','envelope_config'}.intersection(settings['source']), 'Held-out path leaked')
            settings_path=run_dir/'worker_settings.json';new_json(settings_path,settings)
            worker=run_process([self.m['python_path'],'-m','tools.full_rq1_seven_subject_fatal_v2.worker',str(settings_path),'--overlay',str(SEAL)],ROOT,
                               run_dir/'worker_process',resources(p,binding,'worker'),p['learning_wall_seconds_per_run'],
                               p['worker_cpu_soft_seconds'],p['worker_cpu_hard_seconds'],run_dir,p,on_poll=broker.poll if broker else None)
            new_json(run_dir/'worker_process_receipt.json',worker)
            if worker['resource_stop'] in {'DISK_RESERVE','EVIDENCE_CAP'}:raise CampaignFatal('Evidence/disk resource stop: '+worker['resource_stop'])
            if worker['returncode']!=0 or worker['timed_out'] or worker['output_cap_hit']:
                failure=load(out/'worker_terminal.json') if (out/'worker_terminal.json').exists() else {}
                from tools.full_rq1_nine_subject_v2.failure import native_delimiter_failure
                native_failure=native_delimiter_failure(failure,settings,self.m['upstream_root'])
                if native_failure:
                    # Preserve the raw KeyError evidence. The derived category
                    # avoids V3's repeated-wrapper-error detector; it is still
                    # FAILED_LEARNING with no metrics and is never retried.
                    failure=dict(failure,native_error_type=failure['error_type'],
                                 error_type='NativeDelimiterBookkeepingFailure',
                                 raw_worker_terminal_sha256=sha(out/'worker_terminal.json'))
                else:shared_worker_failure(failure)
                from .verification import verify_local_failure
                failure_audit=verify_local_failure(run_dir,job,s,self.m)
                return {'status':'FAILED_TIMEOUT' if worker['timed_out'] else 'FAILED_LEARNING',
                        'metrics':None,'worker':worker,'failure':failure,
                        'failure_verification':failure_audit,'noise':failure_audit['noise'],'queries':failure_audit['queries'],
                        'runtime':{'worker':worker['elapsed_seconds']},
                        'failure_category':failure_audit.get('failure_category') or failure.get('source_outcome') or failure.get('error_type') or 'WORKER_TERMINATION'}
            if broker:broker.complete()
            graph=out/'complete_oracle.json';evaluation=run_process([
                self.m['python_path'],'-m','tools.full_rq1_oracle_replay_v2.evaluation','--dataset',s['validation']['path'],
                '--graph',str(graph),'--output',str(run_dir/'held_out_evaluation'),
                '--arity',str(len(f)),'--allowed',s['allowed_characters']],ROOT,run_dir/'evaluation_process',
                resources(p,binding,'evaluation'),p['evaluation_wall_seconds_per_run'],
                p['evaluation_cpu_soft_seconds'],p['evaluation_cpu_hard_seconds'],run_dir,p)
            new_json(run_dir/'evaluation_process_receipt.json',evaluation)
            if evaluation['resource_stop'] in {'DISK_RESERVE','EVIDENCE_CAP'}:raise CampaignFatal('Shared resource stop: '+evaluation['resource_stop'])
            if evaluation['returncode']!=0 and not evaluation['timed_out'] and not evaluation['output_cap_hit']:raise CampaignFatal('Unclassified evaluation/serialization failure')
            if evaluation['returncode']!=0 or evaluation['timed_out'] or evaluation['output_cap_hit']:
                return {'status':'FAILED_EVALUATION','metrics':None,'evaluation':evaluation}
            verification=run_process([self.m['python_path'],'-m','tools.full_rq1_seven_subject_fatal_v2.verification',
                '--manifest',self.m['_manifest_path'],'--job-id',job['job_id']],ROOT,run_dir/'verification_process',
                resources(p,binding,'evaluation'),p['verification_wall_seconds_per_run'],
                p['verification_cpu_soft_seconds'],p['verification_cpu_hard_seconds'],run_dir,p)
            new_json(run_dir/'verification_process_receipt.json',verification)
            if verification['resource_stop'] in {'DISK_RESERVE','EVIDENCE_CAP'}:raise CampaignFatal('Shared resource stop: '+verification['resource_stop'])
            if verification['returncode']!=0 and not verification['timed_out'] and not verification['output_cap_hit']:
                raise CampaignFatal('Independent raw scientific verification rejected completed worker output')
            if verification['returncode']!=0 or verification['timed_out'] or verification['output_cap_hit']:
                return {'status':'FAILED_VERIFICATION','metrics':None,'verification':verification,
                        'failure':{'stage':'INDEPENDENT_VERIFICATION','reason':'Independent process failed or exhausted its bound'}}
            result=load(run_dir/'independent_verification.json')
            result['runtime']={'worker':worker['elapsed_seconds'],'evaluation':evaluation['elapsed_seconds'],
                               'verification':verification['elapsed_seconds']}
            return result
        finally:
            try:
                after=host.readback(binding,p,require_empty=True)
            except BaseException:
                try:host.abort_private(binding,p)
                finally:raise CampaignFatal('Containment cleanup failure; campaign stopped')
            new_json(run_dir/'host_receipt.json',{'before':before,'after':after,'service_unit':binding['service_unit']})
            host.finish(binding,p)


def shared_worker_failure(failure):
    bad={'ImportError','ModuleNotFoundError','AttributeError','NameError','KeyError','TypeError','SyntaxError','CampaignFatal'}
    require(failure.get('error_type') not in bad and failure.get('backend_error_type') not in bad,
            'Shared worker integration failure: '+str(failure.get('backend_error_type') or failure.get('error_type')))
