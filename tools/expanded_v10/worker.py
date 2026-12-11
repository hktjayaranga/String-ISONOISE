"""Low-overhead phase/call profiling around the unchanged fixed-evidence kernel."""
import faulthandler
import json
from pathlib import Path
import resource
import sys
import time
import traceback

from .common import *


def diagnostic_append(path,value):
    # Optional profiling must not replace an exception from the scientific kernel.
    # Required raw/call/result publication still fails closed in the unchanged unit.
    try:append(path,value);return True
    except (MemoryError,OSError):return False


def classify(exc):
    from string_isonoise.oracle.trusted_oracle import UnitDeadlineExceeded
    from string_isonoise.exceptions import OracleExecutionTimeout
    record=getattr(exc,'record',{})
    if isinstance(exc,(UnitDeadlineExceeded,OracleExecutionTimeout)) or record.get('status')=='TIMEOUT':return 'TIMEOUT'
    return 'PROCESS_FAILED'


def main(path):
    settings=read(path);output=Path(settings['output']);worker_limits(int(settings['unit_timeout'])+30)
    diagnostic_reserve=bytearray(256*1024)
    from tools.expanded_v9.controller import verify_final_settings
    from tools.expanded_v10.controller import authorize
    if settings['scope']=='APPROVED_FINAL':
        s=settings['subject'];authorize(settings['campaign'],(s['benchmark_family'],s['subject_identifier']));verify_final_settings(settings)
    elif settings['scope']!='DISPOSABLE_NONFINAL_SMOKE':raise ValueError('Unsupported V10 execution scope')
    import string_isonoise.core.algorithm as algorithm
    import string_isonoise.experiment.random_relabelling as random_module
    import string_isonoise.core.detection_oracle as learner
    # No learner, disagreement, mutation, label, RNG or parameter substitution occurs.
    counts={'decision_tree_fits':0};phase='PREPARATION';last_failure_phase=None;phase_times={};started=time.monotonic()
    def stage(name,fn):
        def wrapped(*a,**kw):
            nonlocal phase,last_failure_phase
            old=phase;phase=name;t=time.monotonic();diagnostic_append(output/'phase_events.jsonl',dict(phase=name,event='STARTED',elapsed=t-started))
            try:return fn(*a,**kw)
            except BaseException:
                last_failure_phase=name;raise
            finally:
                elapsed=time.monotonic()-t;phase_times[name]=phase_times.get(name,0)+elapsed
                diagnostic_append(output/'phase_events.jsonl',dict(phase=name,event='ENDED',seconds=elapsed));phase=old
        return wrapped
    algorithm.string_isonoise=stage('SISON',algorithm.string_isonoise)
    random_module.random_relabelling=stage('RND',random_module.random_relabelling)
    original=learner.DecisionTreeClassifier.fit
    def fit(self,*a,**kw):
        counts['decision_tree_fits']+=1
        if counts['decision_tree_fits']%1000==0:
            usage=resource.getrusage(resource.RUSAGE_SELF)
            diagnostic_append(output/'fit_progress.jsonl',dict(**counts,phase=phase,elapsed=time.monotonic()-started,
                user_cpu_seconds=usage.ru_utime,system_cpu_seconds=usage.ru_stime,peak_rss_kib=usage.ru_maxrss))
        return original(self,*a,**kw)
    learner.DecisionTreeClassifier.fit=fit
    original_build=learner.build_detection_oracle
    learner.build_detection_oracle=stage('EVALUATION_OD_BUILD',original_build)
    stacks=(output/'sampled_stacks.log').open('w')
    faulthandler.enable(file=stacks);faulthandler.dump_traceback_later(30,repeat=True,file=stacks)
    try:
        from tools.expanded_v9.unit import execute
        execute(settings)
    except BaseException as exc:
        # Release only after the kernel has failed. Never collect/retry a fit or
        # resume the algorithm in response to memory pressure.
        diagnostic_reserve=None
        import gc
        collected_after_failure=gc.collect()
        create(output/'execution_failure.json',dict(status=classify(exc),error_type=type(exc).__name__,reason=str(exc),
            phase=last_failure_phase or phase,label=None,metrics=None,elapsed_seconds=time.monotonic()-started,
            post_failure_collected_objects=collected_after_failure,kernel_resumed=False))
        (output/'failure_traceback.log').write_text(traceback.format_exc());raise
    finally:
        faulthandler.cancel_dump_traceback_later();stacks.close()
        usage=resource.getrusage(resource.RUSAGE_SELF);children=resource.getrusage(resource.RUSAGE_CHILDREN)
        create(output/'profile_summary.json',dict(elapsed_seconds=time.monotonic()-started,phase_seconds=phase_times,
            counts=counts,user_cpu_seconds=usage.ru_utime,system_cpu_seconds=usage.ru_stime,
            child_user_cpu_seconds=children.ru_utime,child_system_cpu_seconds=children.ru_stime,
            peak_rss_kib=usage.ru_maxrss,child_peak_rss_kib=children.ru_maxrss,
            profiling='Phase wrappers and fit call counts only; unchanged scientific arguments/default learners'))


if __name__=='__main__':main(sys.argv[1])
