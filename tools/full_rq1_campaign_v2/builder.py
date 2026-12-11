"""Static manifest/approval-template generation. Does not execute source or grant approval."""
import argparse
from pathlib import Path
from .common import *
from .preparation import make_plan,host_binding
from .manifest import validate_policy
from .dependencies import pinned_dependencies


def preparation_manifest(phase,subjects,policy_ref,output_root,*,compiler=None,rank_context_subjects=None):
    require(phase in {'CALIBRATION','VALIDATION'},'Unknown preparation phase')
    policy=load(bound(policy_ref));validate_policy(policy)
    require((not subjects if phase=='CALIBRATION' else 0<len(subjects)<=12),'Preparation subject scope missing')
    ranked=load(RANKED)['ranked_candidates'];lookup={r['canonical_identity']:dict(r,benchmark_family=f) for f,rows in ranked.items() for r in rows}
    for s in subjects:
        require(s['canonical_identity'] in lookup,'Candidate outside frame')
        for k in ('rank_in_family','buggy_sha256','golden_sha256','original_test_suite_sha256'):
            require(s[k]==lookup[s['canonical_identity']][k],'Static preparation source/rank differs')
    root=Path(output_root);require(root.is_absolute() and root.parent==ROOT/'data' and root.name.startswith('full-rq1-campaign-preparation-') and not root.exists(),'Preparation create-only scope invalid')
    m={'schema':'full-rq1-preparation-batch-v2','status':'PENDING_RESEARCHER_APPROVAL','phase':phase,
       'candidate_frame_sha256':UNIVERSE_SHA,'ranked_metadata_sha256':RANKED_SHA,'subjects':subjects,
       'implementation_sha256':implementation(),'dependencies':pinned_dependencies(),
       'python_path':str(ROOT/'.venv/bin/python'),'resource_policy':policy_ref,
       'output_root':str(root),'host_readiness_root':str(ROOT/'data'/(root.name+'-readiness')),
       'host_binding':host_binding(),'plan':make_plan(phase,subjects),
       'no_automatic_retry':True,'no_learning':True,'dataset_acceptance_is_separate':True}
    if rank_context_subjects is not None:m['rank_context_subjects']=rank_context_subjects
    if phase=='CALIBRATION':
        from .calibration import FIXTURES,FLAGS
        require(compiler is not None,'Pinned compiler required');bound(compiler)
        m['calibration']={'compiler':compiler,'fixtures':FIXTURES,'flags':FLAGS}
    return m


def authorization_template(m,path):
    phase=m['phase'];manifest_sha=sha(path);p=load(bound(m['resource_policy']))
    return {'status':'PENDING','phase':phase,'researcher_name':None,'review_date':None,'confirmation':None,
            'required_confirmation':f'I authorize only the exact {phase} preparation batch bound to manifest {manifest_sha}, with private containment, no automatic retry and no Grammar2Fix learning.',
            'manifest_sha256':manifest_sha,'resource_policy_sha256':m['resource_policy']['sha256'],
            'implementation_list_sha256':digest(m['implementation_sha256']),'output_root':m['output_root'],
            'permitted_job_ids':[j['job_id'] for j in m['plan']['preparation']],
            'host_setup_authorized':False,'session_id':'session-'+phase.lower()+'-001',
            'session_job_limit':len(m['plan']['preparation']),
            'session_wall_seconds':len(m['plan']['preparation'])*p['service_seconds_per_job']}


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--spec',required=True,type=Path);p.add_argument('--output-dir',required=True,type=Path);a=p.parse_args(argv)
    try:
        spec=load(a.spec);m=preparation_manifest(spec['phase'],spec['subjects'],spec['resource_policy'],spec['output_root'],compiler=spec.get('compiler'),rank_context_subjects=spec.get('rank_context_subjects'))
        a.output_dir.mkdir(parents=True,exist_ok=False);path=a.output_dir/'manifest_PENDING.json';new_json(path,m)
        new_json(a.output_dir/'authorization_PENDING.json',authorization_template(m,path))
        print({'result':'PENDING_BATCH_PREPARED','manifest_sha256':sha(path),'execution_authorized':False});return 0
    except Exception as exc:print({'result':'FAIL_CLOSED','reason':str(exc)});return 2

if __name__=='__main__':raise SystemExit(main())
