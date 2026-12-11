"""Unchanged normal C builds plus separate, explicitly diagnostic UBSan builds."""
from .common import *


def _build(subject,receipt,root,policy):
    if subject['benchmark_family']=='QuixBugs':return dict(status='PYTHON_NO_COMPILATION',diagnostics={})
    from string_isonoise.oracle.c_trusted_oracle import resolve_c_subject,build_c_subject,bounded_run
    root=Path(root)
    spec=resolve_c_subject(family_type(subject),Path(receipt['mirror_root']),subject['subject_identifier'],
        build_root=root/'normal',require_binaries=False,kill_grace_seconds=policy['c_kill_grace_seconds'])
    normal=build_c_subject(spec,timeout_seconds=policy['compiler_command_seconds'])
    diagnostics={};directory=root/'ubsan_DIAGNOSTIC_ONLY';directory.mkdir(parents=True,exist_ok=False)
    for role,source in [('buggy',spec.buggy_source),('golden',spec.golden_source)]:
        binary=directory/role
        if spec.family=='IntroClass':flags=['-Wall','-fno-stack-protector']
        else:flags=['-fno-optimize-sibling-calls','-fno-strict-aliasing','-fno-asm','-std=c99']
        command=['gcc',*flags,'-fsanitize=undefined,bounds','-fno-sanitize-recover=all',str(source),'-o',str(binary)]
        if spec.family=='Codeflaws':command+=['-lm','-s','-O2']
        result=bounded_run(command,timeout=policy['compiler_command_seconds'],cwd=directory)
        row=dict(argv=command,returncode=result.returncode,stdout_hex=result.stdout.hex(),stderr_hex=result.stderr.hex(),source_sha256=sha(source),binary=str(binary))
        create(directory/(role+'_compile.json'),row)
        if result.returncode:raise ValueError('Diagnostic compilation failed; no semantic label: '+str(source))
        row['binary_sha256']=sha(binary);diagnostics[role]=row
    return dict(status='BUILT',normal=normal,build_root=str(root/'normal'),diagnostics=diagnostics)


def build(subject,receipt,root,policy):
    # A compiler must remain bounded even if its supervising Python child dies.
    # Prefixing the unchanged compiler argv does not change source/flags or labels.
    if subject['benchmark_family']=='QuixBugs':return _build(subject,receipt,root,policy)
    from string_isonoise.oracle import c_trusted_oracle as c
    if sha(c.GNU_WATCHDOG)!=c.GNU_WATCHDOG_SHA256:raise ValueError('Compiler watchdog identity changed')
    previous=c.bounded_run;calls=[]
    def compile_call(command,*,timeout,**kwargs):
        import shutil
        if Path(shutil.which(str(command[0])) or '/missing').resolve()!=Path(shutil.which('gcc')).resolve() or kwargs.get('program'):
            raise ValueError('Unsupported compiler operation')
        grace=policy['c_kill_grace_seconds']
        actual=[str(c.GNU_WATCHDOG),f'--kill-after={grace}s',str(timeout)+'s',*command]
        result=previous(actual,timeout=timeout+grace+.15,**kwargs)
        calls.append(dict(ordinary_compiler_argv=command,actual_argv=actual,returncode=result.returncode,
            stdout_hex=result.stdout.hex(),stderr_hex=result.stderr.hex(),timeout_seconds=timeout,kill_grace_seconds=grace))
        return result
    c.bounded_run=compile_call
    try:return _build(subject,receipt,root,policy)
    finally:
        c.bounded_run=previous
        create(Path(root)/'bounded_compiler_calls.json',calls)
