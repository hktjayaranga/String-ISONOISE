"""Bounded clean-evidence bridge check, never a full RQ1 or final-condition run."""
import argparse
import sys
from .common import *


def worker(request):
    worker_limits(85)
    import string_isonoise.grammar2fix.baseline as baseline
    from string_isonoise.grammar2fix.baseline import export_evidence
    from string_isonoise.exceptions import UpstreamError
    settings=read(request); output=Path(settings['output'])
    original=baseline.subprocess.run
    def route(command,*args,**kwargs):
        if isinstance(command,list) and command[1:3]==['-m','string_isonoise.grammar2fix.c_baseline_worker']:
            command=list(command);command[2]='tools.expanded_v11.c_boundary_worker'
        return original(command,*args,**kwargs)
    baseline.subprocess.run=route
    try:
        export_evidence(subject=settings['subject'],benchmark=Path(settings['benchmark']),
            benchmark_type=settings['benchmark_type'],output=output,seed=17,
            run_id='V11-DISPOSABLE-SOURCE-BOUNDARY',timeout=60,f=tuple(settings['seed']),
            oracle_timeout=2,c_build_root=Path(settings['build']),c_kill_grace_seconds=2)
    finally:baseline.subprocess.run=original


def main(revision='corrected_module_control'):
    from tools.expanded_v7 import packaging
    from string_isonoise.oracle.c_trusted_oracle import resolve_c_subject,build_c_subject
    plan=read(OUT/'two_label_case_plan_before_execution.json')
    create(OUT/('source_boundary_generation_'+revision+'_plan_before_execution.json'),dict(scope='DISPOSABLE_NONFINAL',
        cohort_count=2,split_sha256=sha(OUT/'source_safe_split_200_PROPOSED.json'),
        seed=17,whole_timeout=60,supervisor_timeout=70,direct_timeout=2,kill_grace=2,
        invalid_query='UNLABELLED_ABORT_BEFORE_PROGRAM_EXECUTION',alphabet_changed=False,
        source_boundary_sha256=sha(Path(__file__).with_name('source_boundary.py'))))
    results=[]
    for index,row in enumerate(plan['subjects']):
        subject=row['subject']; output=OUT/'label_generation'/revision/str(index)
        old=packaging.disposable_destination
        def destination(path):
            path=Path(path).resolve()
            if not path.is_relative_to(OUT/'label_generation'):raise ValueError('Unsafe disposable namespace')
            return path
        packaging.disposable_destination=destination
        try:receipt=packaging.prepare_subject(subject,row['proposal'],output/'train_only')
        finally:packaging.disposable_destination=old
        packaging.verify_mirror(receipt)
        family='Codeflaws' if subject['benchmark_family']=='Codeflaws' else 'IntroClass'
        spec=resolve_c_subject(family,receipt['mirror_root'],subject['subject_identifier'],build_root=output/'build',require_binaries=False,kill_grace_seconds=2)
        build_c_subject(spec,timeout_seconds=30)
        settings=dict(subject=subject['subject_identifier'],benchmark=receipt['mirror_root'],benchmark_type=family,
            output=str(output/'clean'),seed=receipt['protected_seed'],build=str(output/'build'),scope='DISPOSABLE_NONFINAL')
        create(output/'generation_settings.json',settings)
        execution=run([sys.executable,'-m','tools.expanded_v11.domain_generation_control','_worker',str(output/'generation_settings.json')],output/'generation.log',70)
        rejections=output/'clean/source_domain_rejections.jsonl'
        generated=None
        if execution['status']=='COMPLETED':generated=packaging.validate_generated_evidence(output/'clean',receipt)
        result=dict(subject_id=subject['subject_identifier'],execution=execution,
            source_rejections=[__import__('json').loads(s) for s in rejections.read_text().splitlines()] if rejections.exists() else [],
            generated_evidence=generated,production_approved=False,split_sha256=sha(OUT/'source_safe_split_200_PROPOSED.json'),
            detector_run=False,full_RQ1_experiment_run=False,program_semantics_changed=False)
        create(output/'control_result.json',result);results.append(result)
        print(settings['subject'],execution['status'],'domain_rejections',len(result['source_rejections']),flush=True)
    create(OUT/('source_boundary_generation_'+revision+'_results.json'),dict(subjects=results))


if __name__=='__main__':
    if len(sys.argv)>1 and sys.argv[1]=='_worker':worker(sys.argv[2])
    else:main()
