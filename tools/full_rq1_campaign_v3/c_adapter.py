"""V4 C comparison with an explicitly approved, separate diagnostic virtual-space binding.

No default diagnostic allowance exists. Physical memory remains bounded by the
same private aggregate cgroup. An ASan startup failure is never semantic FAIL.
"""
import time
from pathlib import Path
from .common import require,sha
from tools.full_rq1_validation_v4.execution import run_process,_process_state,_decode_stdout


def evaluate(subject,value,attempt,index,build,resources,deadline):
    from .domain import c_payload
    payload=c_payload(value,subject['domain'],subject.get('source_guards',{}))
    diagnostic_as=resources.get('diagnostic_address_space_bytes')
    require(type(diagnostic_as) is int and diagnostic_as>=resources['address_space_bytes'], 'Approved diagnostic address-space binding absent')
    case=Path(attempt)/'calls'/f'{index:03d}';case.mkdir(parents=True,exist_ok=False)
    inp=case/'stdin.bin'
    with inp.open('xb') as stream:stream.write(payload)
    records={}
    def answer(outcome,reason=None):
        return {'outcome':outcome,'reason':reason,'records':records,'stdin_path':str(inp),'stdin_sha256':sha(inp)}
    for role in ('buggy','golden'):
        for mode in ('normal','diagnostic'):
            binary=build['binaries'][role+'_'+mode]
            require(sha(binary['path'])==binary['sha256'],'C binary changed')
            effective=dict(resources,address_space_bytes=diagnostic_as if mode=='diagnostic' else resources['address_space_bytes'])
            remaining=deadline-time.monotonic();require(remaining>0,'Source deadline exhausted')
            if mode=='diagnostic' and 'diagnostic_broker_root' in resources:
                from .diagnostic_broker import request
                rec=request(resources,index,role,binary,inp,deadline)
            else:
                rec=run_process([binary['path']],case,case/(role+'-'+mode),effective,
                                min(resources['per_call_wall_seconds'],remaining),resources['call_cpu_soft_seconds'],resources['call_cpu_hard_seconds'],stdin_path=inp)
            rec['effective_address_space_bytes']=effective['address_space_bytes'];records[role+'_'+mode]=rec
            state=_process_state(rec)
            if state is not None:return answer('UNDEFINED_EXECUTION' if mode=='diagnostic' and state=='CRASH' else state,role+'/'+mode+' '+state)
            if mode=='diagnostic' and Path(rec['stderr_path']).stat().st_size:return answer('UNDEFINED_EXECUTION',role+' diagnostic stderr')
        if _decode_stdout(records[role+'_normal'])!=_decode_stdout(records[role+'_diagnostic']):return answer('INCONCLUSIVE',role+' normal/diagnostic mismatch')
    return answer('DEFINED_PASS' if _decode_stdout(records['buggy_normal'])==_decode_stdout(records['golden_normal']) else 'DEFINED_FAIL')
