"""Reject source-undefined trusted executions without inventing a semantic label.

This candidate boundary is NOT a silently revised fuzzer or detection mutator.
Unsupported dynamic queries abort the disposable generation with no label.
"""
from string_isonoise.exceptions import UpstreamError
from tools.expanded_v10.policy import source_defined


class SourceUndefinedInput(UpstreamError):
    pass


def require_source_defined(x, subject_id):
    if (not isinstance(x,tuple) or len(x)!=1 or type(x[0]) is not str or '\0' in x[0]
            or not source_defined(x,subject_id)):
        raise SourceUndefinedInput('UNLABELLED_SOURCE_UNDEFINED_OR_UNSERIALIZABLE_INPUT: '+repr(x))


def guarded_class(original,record):
    class GuardedOracle(original):
        def run(self,role,x):
            try:require_source_defined(x,self.spec.subject)
            except SourceUndefinedInput as exc:
                record(dict(subject_id=self.spec.subject,role=role,input=list(x),
                            status='UNLABELLED_SOURCE_DOMAIN_REJECTION',label=None,reason=str(exc),program_executed=False))
                raise
            return super().run(role,x)
    return GuardedOracle

