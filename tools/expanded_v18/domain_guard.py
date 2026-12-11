"""Oracle boundary only: invalid queries abort, never skip or receive a label."""
from contextlib import contextmanager
from .common import OUT,SCIENCE_FILES,strict_read,source_domain,digest


@contextmanager
def guarded_executions():
    from tools.expanded_v13 import runtime
    original=runtime.RawExecutions
    domains=strict_read(OUT/SCIENCE_FILES['domains'])['subjects']
    class Guarded(original):
        def execute(self,role,x):
            policy=domains.get(self.subject['subject_identifier'])
            if policy is not None and not source_domain(x,policy):
                self.failed=True
                record=dict(role=role,input=list(x),input_identity_sha256=digest(list(x)),
                    status='UNLABELLED_SOURCE_DOMAIN_REJECTION',label=None,
                    reason='PROSPECTIVE_SOURCE_BUFFER_DOMAIN',program_executed=False)
                self.sink(record)
                raise runtime.UnlabelledExecution(record)
            return super().execute(role,x)
    runtime.RawExecutions=Guarded
    try:yield
    finally:runtime.RawExecutions=original
