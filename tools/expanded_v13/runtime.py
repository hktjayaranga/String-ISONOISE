"""Raw execution only. Learning and independent verification compare separately."""
import re
import time
from .common import *


class UnlabelledExecution(RuntimeError):
    def __init__(self,record):
        self.record=record
        super().__init__('Unlabelled '+record.get('status','EXECUTION')+': '+record.get('reason',''))


class RawExecutions:
    def __init__(self,subject,receipt,build,policy,sink,*,heldout=()):
        self.subject,self.receipt,self.build,self.policy,self.sink=subject,receipt,build,policy,sink
        self.heldout={tuple(x) for x in heldout};self.failed=False
        if subject['benchmark_family']!='QuixBugs':
            from string_isonoise.oracle.c_trusted_oracle import resolve_c_subject,CProgramTrustedOracle
            self.spec=resolve_c_subject(family_type(subject),Path(receipt['mirror_root']),subject['subject_identifier'],
                build_root=build['build_root'],kill_grace_seconds=policy['c_kill_grace_seconds'])
            self.normal=CProgramTrustedOracle(self.spec,timeout_seconds=policy['direct_oracle_seconds'])

    def execute(self,role,x):
        x=tuple(x);started=time.monotonic()
        row=dict(role=role,input=list(x),input_identity_sha256=digest(list(x)),status='UNLABELLED_EXECUTION',label=None)
        try:
            if self.failed:raise ValueError('Earlier execution failure is latched; no further labels')
            from string_isonoise.grammar2fix.serialization import Serialization
            codec=Serialization(len(self.receipt['protected_seed']))
            if codec.deserialize(codec.serialize(x))!=x:raise ValueError('Ambiguous serialization')
            if x in self.heldout:raise ValueError('VALIDATION_LEAKAGE_BLOCKED_BEFORE_EXECUTION')
            if role not in ('buggy','golden'):raise ValueError('Unknown role')
            if self.subject['benchmark_family']=='QuixBugs':
                from tools.expanded_v7.bounded_quix import run_python
                folder='python_programs' if role=='buggy' else 'correct_python_programs'
                source=Path(self.receipt['mirror_root'])/folder/(self.subject['subject_identifier']+'.py')
                result=run_python(source,self.subject['subject_identifier'],x,timeout=self.policy['direct_oracle_seconds'])
                row.update(execution=result,source_sha256=sha(source))
                if result['status']!='RETURNED':raise ValueError('Python '+result['status'])
                value=result['value']
            else:
                from tools.expanded_v11.source_boundary import require_source_defined
                require_source_defined(x,self.subject['subject_identifier'])
                if re.fullmatch(r'-[nEe]+',x[0]):raise ValueError('Ambiguous GNU echo option-only argument')
                from string_isonoise.oracle import c_trusted_oracle as c
                diagnostic=self.build['diagnostics'][role]
                if sha(diagnostic['binary'])!=diagnostic['binary_sha256']:raise ValueError('Diagnostic binary changed')
                echo=c.bounded_run(['echo',x[0]],timeout=self.policy['direct_oracle_seconds'])
                if echo.returncode:raise ValueError('Input echo failed')
                import tempfile
                with tempfile.TemporaryDirectory(prefix='v13-ubsan-') as tmp:
                    checked=c.bounded_run([diagnostic['binary']],input=echo.stdout,cwd=tmp,program=True,
                        timeout=self.policy['c_diagnostic_seconds'],kill_grace_seconds=self.policy['c_kill_grace_seconds'])
                row['ubsan_diagnostic']=dict(returncode=checked.returncode,stdout_hex=checked.stdout.hex(),stderr_hex=checked.stderr.hex(),binary_sha256=diagnostic['binary_sha256'])
                if checked.returncode or b'runtime error:' in checked.stderr or b'UndefinedBehaviorSanitizer' in checked.stderr:
                    raise ValueError('SOURCE_UNDEFINED_OR_FAILED_DIAGNOSTIC_EXECUTION')
                diagnostic_text=checked.stdout.decode('utf-8').replace('\r\n','\n').replace('\r','\n')
                captured=[];original=c.bounded_run
                def observe(command,**kwargs):
                    completed=original(command,**kwargs)
                    captured.append(dict(argv=[str(v) for v in command],program=kwargs.get('program',False),
                        returncode=completed.returncode,stdout_hex=completed.stdout.hex(),stderr_hex=completed.stderr.hex()))
                    return completed
                c.bounded_run=observe
                try:value=self.normal.run(role,x)
                finally:c.bounded_run=original;row['normal_execution']=captured
                if value!=diagnostic_text:raise ValueError('NORMAL_VERSUS_DIAGNOSTIC_OUTPUT_DISAGREEMENT')
                row['source_sha256']=sha(self.spec.buggy_source if role=='buggy' else self.spec.golden_source)
            # Value is obtained only from the ordinary, frozen program adapter.
            row.update(status='RETURNED',value=value,value_sha256=digest(value))
            return value
        except Exception as exc:
            import subprocess
            from string_isonoise.exceptions import OracleExecutionTimeout
            self.failed=True
            status='TIMEOUT' if isinstance(exc,(subprocess.TimeoutExpired,OracleExecutionTimeout)) or 'Python TIMEOUT' in str(exc) else 'UNLABELLED_EXECUTION'
            row.update(status=status,error_type=type(exc).__name__,reason=str(exc),label=None)
            raise UnlabelledExecution(row) from exc
        finally:
            row['elapsed_seconds']=time.monotonic()-started
            self.sink(row)
